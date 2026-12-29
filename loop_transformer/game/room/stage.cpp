#include "stage.hpp"

namespace game {
namespace {
constexpr double CATCH_UP = 4*TICK;
void add(std::vector<std::string>& to, const std::vector<std::string>& more) { to.insert(to.end(), more.begin(), more.end()); if (to.size() > 128) to.erase(to.begin(), to.end()-128); }
}
Scene::Scene(Room& r) : room(r), head(r.common()+",\"grid\":[") {
    for (const auto& c : r.cars) { if (!host && c->owned && !c->withdrawn) host = c.get(); seen[c.get()] = telemetry(r.host, *c); }
    for (const Car* c : r.order()) { if (head.back() != '[') head += ','; head += seen[c]; head += ','; head += trackside(*c); head += '}'; }
    head += "],";
}
std::string Scene::page(Car& c) const {
    std::string s = "{"+head+"\"car\":"+seen.at(&c)+","+cockpit(c)+"}";
    if (room.weather) {        // with the words for this car; nothing when the race is dry
        const Weather& w = *room.weather; std::string tyres = c.tyres; for (char& x : tyres) x = char(std::tolower(static_cast<unsigned char>(x)));
        s += ",\"weather\":"+Json::object({{"rain", round(w.rain, 3)}, {"water", round(w.water, 3)}, {"kind", SKIES[int(w.kind)]}, {"text", w.words(tyres)}}).dump();
    }
    s += ",\"box\":{\"s\":"; write(s, c.box_s); s += ",\"y\":"; write(s, pit::SIDE); s += "},\"host\":"; s += &c == host ? "true" : "false"; s += ",\"paused\":"; s += c.pause ? "true" : "false"; return s;
}
void Stage::show(Room& r, double skipped, bool runs) {
    const Scene now(r); struct New { Car* c; std::string frame; double until; }; std::vector<New> fresh; for (const auto& c : r.cars) if (c->present) fresh.push_back({c.get(), now.page(*c), c->last+c->lease()});
    std::lock_guard<std::mutex> l(m);
    for (New& f : fresh) { Page& p = pages[f.c->id]; p.frame = std::move(f.frame); p.until = f.until; add(p.events, f.c->events); f.c->events.clear(); }
    for (const auto& c : r.cars) if (std::none_of(looks.begin(), looks.end(), [&](const auto& x) { return x.first == c->look; })) looks.emplace_back(c->look, c->look_body);
    while (looks.size() > 64) looks.erase(looks.begin());              // a page may ask for a look just after the next tick has changed the body
    at = r.last; lag = skipped; on = runs; edition++; shown.notify_all();
}
std::string Stage::read(const std::string& id, bool agent, double now) {
    std::lock_guard<std::mutex> l(m); const auto f = pages.find(id); if (f == pages.end() || f->second.frame.empty()) return "";
    Page& p = f->second; std::string s = p.frame; if (agent) { if (!p.info.empty()) s += ","+p.info; } else { s += ",\"events\":"+Json(p.events).dump(); p.events.clear(); }
    s += now < p.until ? ",\"connected\":true,\"lag\":" : ",\"connected\":false,\"lag\":"; write(s, round(lag+(on ? std::max(0., now-at-TICK) : 0.), 4)); return s+"}";
}
std::vector<std::string> Stage::mail(const std::string& id) { std::lock_guard<std::mutex> l(m); std::vector<std::string> out; const auto f = pages.find(id); if (f != pages.end()) out.swap(f->second.events); return out; }
void Stage::enter(const std::string& id) { std::lock_guard<std::mutex> l(m); pages[id] = {}; }
void Stage::leave(const std::string& id) { std::lock_guard<std::mutex> l(m); pages.erase(id); }
void Stage::clear(const std::string& id) { std::lock_guard<std::mutex> l(m); const auto f = pages.find(id); if (f != pages.end()) f->second.events.clear(); }
void Stage::inform(const std::string& id, std::string fields) { std::lock_guard<std::mutex> l(m); const auto f = pages.find(id); if (f != pages.end()) f->second.info = std::move(fields); }
std::string Stage::look(const std::string& name) { std::lock_guard<std::mutex> l(m); for (const auto& x : looks) if (x.first == name) return x.second; return ""; }
uint64_t Stage::next(uint64_t seen) { std::unique_lock<std::mutex> l(m); shown.wait_for(l, std::chrono::duration<double>(2*TICK), [&] { return edition != seen; }); return edition; }
void Stage::run(Room& r, double now, double& skipped) {
    const double debt = std::max(0., now-r.last-CATCH_UP); skipped += debt; r.last += debt;
    while (r.last+TICK <= now) { r.last += TICK; r.wall = r.last; r.step(); show(r, skipped, true); }
}
}
