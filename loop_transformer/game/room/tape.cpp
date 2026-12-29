#include "tape.hpp"
#include <cmath>
#include <cstring>

namespace game {
void Tape::turn() {
    auto s = std::make_shared<Step>(); s->n = n++; s->calls.swap(now); steps.push_back(std::move(s));
    while (double(steps.size()) > std::nearbyint((BEFORE+AFTER+3)/TICK)) steps.pop_front();
}
void Tape::note(const char* name, int car, const double* v, int count) { now.push_back({name, car, std::vector<double>(v, v+count), -1}); if (!std::strcmp(name, "world_step")) turn(); }
void Tape::made(int64_t number, bool step) { now.push_back({"", -1, {}, number}); if (step) turn(); }
void Tape::keep(const World* w, const Driver& d) {
    if (!copies.empty() && double(n-copies.back().n) < std::nearbyint(1/TICK)) return;
    World* c = world_copy(w); if (!c) throw std::bad_alloc();
    copies.push_back({n, Wire::own(c), now.size(), std::make_shared<const Driver>(d)}); while (double(copies.size()) > std::nearbyint(BEFORE+AFTER+3)) copies.pop_front();
}
Tape::Kept Tape::cut(int64_t at) const {
    if (copies.empty()) throw std::logic_error("no copy of the world was kept");
    const Copy* best = nullptr; const auto off = [&](const Copy& c) { return std::fabs(double(at-c.n)-BEFORE/TICK); };
    for (const Copy& c : copies) if (double(c.n) <= double(at)-std::nearbyint(1.5/TICK) && (!best || off(c) < off(*best))) best = &c;
    if (!best) best = &copies.front();
    Kept k; k.first = *best; k.at = at-best->n; for (const auto& s : steps) if (s->n >= best->n) k.steps.push_back(s);
    k.whole = int64_t(k.steps.size()) == n-best->n && k.at > 0;
    if (!k.steps.empty()) { auto s = std::make_shared<Step>(*k.steps[0]); s->calls.erase(s->calls.begin(), s->calls.begin()+long(std::min(best->said, s->calls.size()))); k.steps[0] = std::move(s); }
    return k;
}
int64_t Tape::oldest() const {
    for (const auto& s : steps) for (const Call& c : s->calls) if (c.made >= 0) return c.made;
    for (const Call& c : now) if (c.made >= 0) return c.made;
    return INT64_MAX;
}
}
