#include "tables.hpp"
#include "book/threads.hpp"

namespace game::car {
using book::Book; using book::V;
Vec vec(const V& v) { return {v[0].d(), v[1].d(), v[2].d()}; }
namespace {
std::string or_nothing(const V& v) { return v.none() ? std::string() : v.s(); }
std::string stem(std::string s) { s = s.substr(0, s.find(',')); while (!s.empty() && (s.back() == ' ' || (s.back() >= '0' && s.back() <= '9'))) s.pop_back(); return s; }
void flat(std::vector<double>& out, const V& v) { if (v.row()) { for (const V& x : v.r()) flat(out, x); } else out.push_back(v.d()); }
Tables build() {
    const Book& b = book::book(); Tables t;
    for (const auto& [name, r] : b.parts.f().fields) {
        Part p; p.id = name.s(); p.name = r["name"].s(); p.group = r["group"].s(); const size_t dot = p.id.find('.'); p.kind = p.id.substr(0, dot); p.place = dot == std::string::npos ? "" : p.id.substr(dot+1);
        p.mass = r["mass"].d(); p.pos = vec(r["pos"]); p.rot = vec(r["rot"]); p.explode = vec(r["explode"]); const V& box = b.box[name]; p.size = vec(box[0]); p.centre = vec(box[1]); p.drawn = r["mesh"].get("glb") ? true : false;
        const std::string body = r["body"].s(); p.body = body.compare(0, 4, "link") == 0 ? -1 : body.compare(0, 8, "upright.") == 0 ? 1+body[8]-'0' : body.compare(0, 6, "wheel.") == 0 ? 5+body[6]-'0' : 0;
        for (const V& v : r["variants"].r()) {
            Variant w{v["id"].s(), v["name"].s(), v["mass"].d(), {}};
            for (const auto& [k, x] : v["data"].f().fields) { Data::Field f{k.s(), {}, {}}; if (x.text()) f.text = x.s(); else flat(f.x, x); w.data.fields.push_back(std::move(f)); }
            p.variants.push_back(std::move(w));
        }
        p.usual = p.variant(r["default"].s()); const std::string end = p.id.substr(p.id.rfind('.')+1).substr(0, 2); for (int c = 0; c < 4; c++) if (end == CORNERS[c]) p.corner = c;
        t.parts.push_back(std::move(p));
    }
    const int n = int(t.parts.size()); for (int i = 0; i < n; i++) { t.part.add(t.parts[size_t(i)].id, i); t.kinds[t.parts[size_t(i)].kind].push_back(i); }
    for (int i = 0; i < n; i++) {
        const V& r = b.parts[t.parts[size_t(i)].id]; Part& p = t.parts[size_t(i)]; for (const V& x : r["needs"].r()) { p.needs.push_back(t.part.at(x.s())); t.parts[size_t(p.needs.back())].users.push_back(i); }
        if (const V c = r.get("carrier")) p.carrier = t.part.at(c.s());
    }
    for (const V& i : b.order.r()) t.order.push_back(t.part.at(i.s()));
    for (const int i : t.order) if (t.parts[size_t(i)].carrier >= 0) t.parts[size_t(t.parts[size_t(i)].carrier)].rides.push_back(i);
    for (const JointName& j : JOINT_NAMES) for (int i = 0; i < j.count; i++) t.joints.push_back(std::string(j.name)+"."+to_s(i));
    for (int j = 0; j < JOINTS; j++) t.joint.add(t.joints[size_t(j)], j);
    t.systems.reserve(1000); t.screws.reserve(b.screws.f().fields.size());
    for (const auto& [name, r] : b.screws.f().fields) {
        Screw s; s.id = name.s(); s.name = r["name"].s(); s.stem = stem(s.name); s.grade = r["grade"].s(); s.head = r["head"].s(); s.lock = r["lock"].s(); s.part = t.part.at(r["part"].s()); s.onto = t.part.at(r["onto"].s());
        s.size = int(r["size"].d()); s.pos = vec(r["pos"]); s.axis = vec(r["axis"]); s.pitch = r["pitch"].d(); s.diameter = r["diameter"].d(); s.length = r["length"].d(); s.turns = r["turns"].d(); s.torque = r["torque"].d(); s.torque_said = Num(r["torque"]);
        s.per_turn = r["clampPerTurn"].d(); s.nut = r["nut"].d(); s.yield = r["yield"].d(); s.ultimate = r["ultimate"].d(); s.room = r["breakTurns"].d();
        s.clamp = clamp_at(s, s.torque); s.right = {s.turns+s.clamp/s.per_turn, s.clamp, s.nut*s.diameter*1e-3*s.clamp, 1.};
        const int me = int(t.screws.size());
        if (const std::string j = or_nothing(r["joint"]); !j.empty()) {
            s.joint = t.joint.at(j); std::vector<int>& mine = t.joined[size_t(s.joint)]; if (mine.empty()) t.joint_order.push_back(s.joint);
            for (const int c : mine) if (t.clusters[size_t(c)].part == s.part && t.clusters[size_t(c)].onto == s.onto) s.row = c;
            if (s.row < 0) { s.row = int(t.clusters.size()); mine.push_back(s.row); t.clusters.push_back({s.joint, s.part, s.onto, {}, s.part == s.onto && s.head == "nut"}); }
            t.clusters[size_t(s.row)].ids.push_back(me);
        }
        if (const std::string q = or_nothing(r["system"]); !q.empty()) {
            s.system = t.system.find(q); if (s.system < 0) { s.system = int(t.systems.size()); t.systems.push_back(q); t.system.add(t.systems.back(), s.system); t.of_system.emplace_back(); }
            t.of_system[size_t(s.system)].push_back(me);
        }
        t.screws.push_back(std::move(s)); t.screw.add(t.screws.back().id, me);
    }
    std::vector<Cluster> sorted; std::vector<int> to(t.clusters.size()); for (const int j : t.joint_order) for (int& c : t.joined[size_t(j)]) { to[size_t(c)] = int(sorted.size()); sorted.push_back(std::move(t.clusters[size_t(c)])); c = int(sorted.size())-1; }
    t.clusters.swap(sorted); for (Screw& s : t.screws) if (s.row >= 0) s.row = to[size_t(s.row)];          // joint by joint: the engine wants the rows of a joint one after the other
    for (int i = 0; i < n; i++) for (const V& f : b.parts[t.parts[size_t(i)].id]["fasteners"].r()) t.parts[size_t(i)].fasteners.push_back(t.screw.at(f.s()));
    t.knobs.reserve(b.adjusters.f().fields.size()); std::vector<char> locks(t.screws.size());
    for (const auto& [name, r] : b.adjusters.f().fields) {
        Knob k; k.id = name.s(); k.name = r["name"].s(); k.kind = r["kind"].s(); k.unit = r["unit"].s(); k.part = t.part.at(r["part"].s()); k.least = Num(r["min"]); k.most = Num(r["max"]); k.step = Num(r["step"]); k.usual = Num(r["default"]);
        if (const std::string l = or_nothing(r["lock"]); !l.empty()) locks[size_t(k.lock = t.screw.at(l))] = 1;
        k.bare = bool(r.get("bare", false)); k.oneway = bool(r.get("oneway", false)); const int me = int(t.knobs.size()); if (k.bare) t.parts[size_t(k.part)].bare.push_back(me);
        t.knobs.push_back(std::move(k)); t.knob.add(t.knobs.back().id, me);
    }
    for (Part& p : t.parts) for (const int f : p.fasteners) if (!locks[size_t(f)]) p.mounts.push_back(f);
    for (const V& r : b.groups.r()) t.groups.push_back(r["id"].s());
    for (const V& r : b.tools.r()) { Tool q{r["id"].s(), r["name"].s(), {}, {}, Num(r["maxTorque"]), bool(r["reads"])}; for (const V& h : r["heads"].r()) q.heads.push_back(h.s()); for (const V& s : r["sizes"].r()) q.sizes.push_back(int(s.d())); t.tools.push_back(std::move(q)); }
    t.gauges.reserve(b.gauges.f().fields.size());
    for (const auto& [name, r] : b.gauges.f().fields) {
        Gauge g; g.id = name.s(); g.name = r["name"].s(); g.kind = g.id.substr(0, g.id.find('.')); g.place = g.kind.size() < g.id.size() ? g.id.substr(g.kind.size()+1) : ""; g.unit = r["unit"].s(); g.part = t.part.at(r["part"].s());
        g.low = Num(r["low"]); g.high = Num(r["high"]); g.step = Num(r["step"]); for (const V& i : r["on"].r()) g.on.push_back(t.part.at(i.s())); for (const V& i : r["off"].r()) g.off.push_back(t.part.at(i.s()));
        const int me = int(t.gauges.size()); t.gauges.push_back(std::move(g)); t.gauge.add(t.gauges.back().id, me);
    }
    return t;
}
}
const Tables& tables() { static const Tables t = build(); return t; }          // built in its place: the names in the indices point into it
}
