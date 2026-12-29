// The door through which the comparisons with Python reach the car as an assembly of parts (car/assembly.hpp), and through which the pit crew uses it until the garage is C++ too.
#include "car/assembly.hpp"
#include "car/book/book.hpp"
#include "room/crew.hpp"
#include <cstring>
#define OUT extern "C" __attribute__((visibility("default")))

namespace game::car {
namespace {
template<class T> Json rows(const std::vector<T>& l) { Json j = Json::list(); for (const T& r : l) { const double* x = reinterpret_cast<const double*>(&r); j.push(std::vector<double>(x, x+sizeof(T)/sizeof(double))); } return j; }
template<class T> Json one(const T& r) { const double* x = reinterpret_cast<const double*>(&r); return std::vector<double>(x, x+sizeof(T)/sizeof(double)); }
Json names(const Assembly& a, const std::vector<int>& parts) { Json j = Json::list(); for (const int i : parts) j.push(a.part(i).id); return j; }
Json bolts(const Assembly& a, const std::vector<int>& screws) { Json j = Json::list(); for (const int i : screws) j.push(a.screw(i).id); return j; }
Json words(const std::vector<std::string>& l) { Json j = Json::list(); for (const auto& s : l) j.push(s); return j; }
Json key(const Assembly& a, const Row& r) { return Json::Items{a.part(r.part).id, a.part(r.onto).id, r.name}; }
Json held(const Assembly::Held& o, const Assembly& a) {
    return Json::Items{rows(o.pieces), rows(a.given), rows(o.ties), rows(a.h.shapes), rows(a.h.pushes), rows(o.clusters), rows(o.seats), rows(o.knobs), Json::Items{one(o.machine)}, rows(o.stack)};
}
std::vector<std::pair<int, Loaded>> loaded(const Assembly& a, const Json& j) { std::vector<std::pair<int, Loaded>> l; for (const Json& x : j.list_()) l.push_back({a.t.joint.at(x[0].str()), {x[1].number(), x[2].number(), x[3].number()}}); return l; }
// Questions: a name, or an object whose first field is the name.
Json answer(Assembly& a, const Json& q) {
    const std::string& k = q.at("ask").str(); const Json& x = q.get("x");
    if (k == "act") return a.act(x);
    if (k == "save") return a.save();
    if (k == "state") return a.state();
    if (k == "damage") return a.damage(x);
    if (k == "tables") { const auto o = a.tables_for_engine(); return held(o, a); }
    if (k == "spread") { Json j = Json::list(); for (const Screw& s : a.t.screws) j.push(scatter(std::to_string(a.seed), s.id)); return j; }
    if (k == "joints") { Json j = Json::object(); for (int n = 0; n < JOINTS; n++) { const Joint r = a.installed_joint(n); j[a.t.joints[size_t(n)]] = std::vector<double>(r.v.begin(), r.v.begin()+r.n); } return j; }
    if (k == "slack") {
        Json l = Json::list(), s = Json::list(), c = Json::list(); for (const Row* r : a.slack()) l.push(key(a, *r));
        for (const auto& r : a.seals()) s.push(std::vector<double>(r.begin(), r.end()));
        for (const char s_ : {'l', 'r'}) c.push(a.cam_share(s_));
        return Json::object({{"slack", l}, {"seals", s}, {"cams", c}, {"charged", a.charged()}, {"state", a.state_of_slack()}, {"gripped", a.gripped()}});
    }
    if (k == "firm") { Json j = Json::object(); for (const std::string& s : a.t.systems) { j[s] = Json::Items{a.firm(s), a.firm(s, .02)}; } for (const char* s : {"oil", "water", "gear_oil", "fuel"}) j[std::string("tight ")+s] = a.tight(s); return j; }
    if (k == "heard") { a.heard(loaded(a, x[0]), x[1].number()); Json l = Json::list(); for (const auto& [j, v] : a.loads) l.push(Json::Items{a.t.joints[size_t(j)], v.peak, v.slip, v.gone}); return l; }
    if (k == "age") { const auto v = x[0].numbers(); const auto p = a.age(v, x[1].null() ? a.pace : x[1].number()); Json j = Json::list(); for (const int n : a.joints_of(p)) j.push(a.t.joints[size_t(n)]); return Json::object({{"passed", words(p)}, {"ended", words(a.ended(p))}, {"any", a.ended_of(p)}, {"joints", j}}); }
    if (k == "wear") return Json::object({{"found", a.wear_found()}, {"record", a.record()}, {"boiling", Json::Items{a.boiling()[0], a.boiling()[1]}}, {"weep", int(a.weeping().size())}});
    if (k == "drive") { a.km += x[0].number(); a.hours += x[1].number(); return {}; }
    if (k == "read") {                                                 // every gauge, without the rules about what has to be off
        Json j = Json::object(); for (const Gauge& g : a.t.gauges) { try { const auto r = a.reading(g); j[g.id] = Json::Items{r.x, r.low.json(), r.high.json()}; } catch (const std::invalid_argument& e) { j[g.id] = std::string(e.what()); } } return j;
    }
    if (k == "inside") {
        Json j = Json::list(); for (int n = 1; n <= 8; n++) { j.push(one(a.cylinder(n))); const auto m = a.meeting(n); j.push(Json::Items{m[0], m[1], m[2], m[3]}); } return j;
    }
    if (k == "films") {
        std::array<double, 5> charge, late; for (size_t i = 0; i < 5; i++) { charge[i] = x[1][i].number(); late[i] = x[4][i].number(); }
        const auto f = a.bearings(x[0].number(), charge, x[2].number(), x[3].boolean(), late); Json j = Json::list(); for (const auto& b : f.each) j.push(one(b)); j.push(one(f.supply)); return j;
    }
    if (k == "matched") { Json j = Json::object(); for (size_t i = 0; i < a.on.size(); i++) for (const auto& [n, v] : a.matched(int(i))) j[a.t.parts[i].id+"/"+a.t.knobs[size_t(n)].id] = v.json(); return j; }
    if (k == "spent") { Json j = Json::list(); for (const Part& p : a.t.parts) if (a.spent(p.id)) j.push(p.id); for (const char* f : {"coolant", "brake_fluid_front", "brake_fluid_rear"}) if (a.spent(f)) j.push(f); return j; }
    if (k == "supply") { const auto s = a.supply(), c = a.current(); return Json::Items{s[0], s[1], s[2], c[0], c[1], c[2]}; }
    if (k == "health") return a.engine_health();
    if (k == "spec") { const auto s = a.spec(); return one(*s); }
    if (k == "still") {                                                // what an inspection starts from: the spec, the joints, and the oil supply of its films
        Json q2 = Json::object({{"ask", "joints"}}), j = Json::object(); const auto s = a.spec(); j["spec"] = one(*s); j["joints"] = answer(a, q2);
        if (a.gallery) j["oil"] = one(*a.gallery); return j;
    }
    if (k == "pit") {                                                  // the work of the pit crew: order, litres in the tank, litres needed
        PitWork w(a, x[0], x[1].number(), x[2].number()); while (!w.step()) {} return Json::Items{w.car->save(), words(w.jobs), w.add, w.seconds, words(w.left)};
    }
    if (k == "seed") { a.seed = x.integer(); return {}; }
    throw std::invalid_argument("no such question: "+k);
}
char* text(const std::string& s) { char* p = static_cast<char*>(std::malloc(s.size()+1)); std::memcpy(p, s.c_str(), s.size()+1); return p; }
}
}
using game::car::Assembly;
OUT void* assembly_new(const char* saved, long long seed) { try { return *saved ? new Assembly(game::Json::parse(saved), seed) : new Assembly(seed); } catch (const std::exception&) { return nullptr; } }
OUT void* assembly_whole(const char* text) { try { const game::Json d = game::Json::parse(text), &l = d.at("live"); auto* a = new Assembly(d.at("save"), l.at("seed").integer()); a->relive(l); return a; } catch (const std::exception&) { return nullptr; } }       // with what a save leaves out
OUT void* assembly_copy(const void* a) { return new Assembly(*static_cast<const Assembly*>(a)); }
OUT void assembly_free(void* a) { delete static_cast<Assembly*>(a); }
OUT char* assembly_ask(void* a, const char* q) {
    std::string out; try { out = game::Json::object({{"answer", game::car::answer(*static_cast<Assembly*>(a), game::Json::parse(q))}}).dump(); } catch (const std::invalid_argument& e) { out = game::Json::object({{"error", e.what()}}).dump(); } catch (const std::exception& e) { out = game::Json::object({{"fault", e.what()}}).dump(); }
    return game::car::text(out);
}
// What a drive has left: rows of the engine's car_held(). Answers {off: parts that came off, rows: first screws of rows that fell out}.
OUT char* assembly_take(void* p, const double* screws, const double* parts, const double* knobs) {
    std::string out; try { Assembly& a = *static_cast<Assembly*>(p); const auto [off, fell] = a.take(screws, parts, knobs); out = game::Json::object({{"answer", game::Json::Items{game::car::names(a, off), game::car::bolts(a, fell)}}}).dump(); } catch (const std::exception& e) { out = game::Json::object({{"fault", e.what()}}).dump(); }
    return game::car::text(out);
}
OUT void assembly_board(void* p) { Assembly& a = *static_cast<Assembly*>(p); a.drifted.assign(a.h.knobs.size(), 0.); a.crept = false; }
OUT char* game_book() {                                                // the parts catalogue, for the comparison with the Python one
    std::string out;
    try { namespace book = game::book; const book::Book& b = book::book(); out = game::Json::object({{"book", b.json()}, {"parts", b.parts.json()}, {"box", b.box.json()}, {"stated", book::sorted(b.stated).json()}, {"order", b.order.json()}}).dump(true); }
    catch (const std::exception& e) { out = game::Json::object({{"error", e.what()}}).dump(); }
    char* p = static_cast<char*>(std::malloc(out.size()+1)); std::memcpy(p, out.c_str(), out.size()+1); return p;
}
