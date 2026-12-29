#include "chassis.hpp"
#include "power.hpp"
#include "running.hpp"
#include "service.hpp"
#include "threads.hpp"
#include "../../base/file.hpp"
namespace game::book {
namespace {
V points(const V& m) {
    if (m.get("shape") == "group") { V out = L(); for (const V& x : iter(m["parts"])) if (!x.get("extra")) out = out+points(x); return out; }
    const V at = m.get("at", L(0, 0, 0)); V out = L(); for (const char* k : {"from", "to"}) if (in(k, m)) out.append(m[k]);
    out = out+m.get("path", L())+m.get("points", L()); const V r = out ? m.get("radius", 0) : V(0);
    if (!out) {
        V s;
        if (in("size", m)) s = m["size"]; else if (m.get("shape") == "wing") s = L(m["span"], m["thickness"], m["chord"]);
        else { const V q = m.get("radius", .02); s = L(2*q, 2*q, 2*q); const V axis = m.get("axis", "y"); s[axis == "x" ? 0 : axis == "y" ? 1 : 2] = m.get("length", m.get("width", 2*q)); }
        const V half = each(s, [](V x) { return x/2; }); out = L(each(half, [](V x) { return -x; }), half);
    }
    V all = L(); for (const V& q : iter(out)) for (const V& e : {-r, r}) all.append(each(range(3), [&](V i) { return at[i]+q[i]+e; })); return all;
}
V number(const Json& j) { return j.is_int() ? V(j.integer()) : V(j.number()); }
V row_at(const V& p, const V& i) { return each(p, [&](V q) { return q[i]; }); }
V r5(const V& v) { return each(v, [](V x) { return round(x, 5); }); }
void tool_board(Book& b) {
    const V every = L(7, 8, 10, 11, 12, 13, 16, 18, 19, 21, 22, 24, 27, 30, 32, 46, 75);
    b.tool("spanners", "Open and ring spanners", L("hex", "nut"), every, 180, false);
    b.tool("ratchet", "Ratchet and sockets", L("hex", "nut"), every, 240, false);
    b.tool("keys", "Hexagon keys", L("socket"), L(3, 4, 5, 6, 8, 10, 12, 14, 17), 110, false);
    b.tool("torx", "Torx drivers", L("torx"), L(20, 25, 30, 40, 45), 50, false);
    b.tool("screwdriver", "Screwdriver", L("cross"), L(2), 8, false);
    b.tool("gun", "Battery impact gun", L("hex", "nut", "socket", "torx"), every+L(3, 4, 5, 6, 14, 17, 20, 25, 40, 45), 520, false);
    b.tool("bar", "Breaker bar", L("hex", "nut"), every, 900, false);
    const V sizes = sorted(unique(every+L(2, 3, 4, 5, 6, 14, 17, 20, 25, 40, 45)));
    b.tool("torque_small", "Torque wrench, 1 to 25 N m", L("hex", "nut", "socket", "torx", "cross"), sizes, 25, true);
    b.tool("torque_mid", "Torque wrench, 15 to 150 N m", L("hex", "nut", "socket", "torx"), sizes, 150, true);
    b.tool("torque_large", "Torque wrench, 140 to 1000 N m", L("hex", "nut", "socket"), sizes, 1000, true);
}
}
V unit(const V& a) { const V n = sqrt(sum(each(a, [](V x) { return x*x; }))); return each(a, [&](V x) { return x/n; }); }
V turned(V y, V x) {
    y = unit(y); const V d = sum(each(zip(x, y), [](V a, V b) { return a*b; })); x = unit(each(zip(x, y), [&](V a, V b) { return a-d*b; }));
    const V z = L(x[1]*y[2]-x[2]*y[1], x[2]*y[0]-x[0]*y[2], x[0]*y[1]-x[1]*y[0]), b = asin(max(-1., min(1., z[0])));
    return each(abs(z[0]) < .99999 ? L(atan2(-z[1], z[2]), b, atan2(-y[0], x[0])) : L(atan2(y[2], y[1]), b, 0.), [](V v) { return round(v, 6); });
}
V rotation(const V& r) {
    const V a = cos(r[0]), b = cos(r[1]), c = cos(r[2]), d = sin(r[0]), e = sin(r[1]), f = sin(r[2]);
    const auto by = [](const V& m, const V& n) { return each(m, [&](V row) { return times(row, n); }); };
    return by(by(L(L(1, 0, 0), L(0, a, -d), L(0, d, a)), L(L(b, 0, e), L(0, 1, 0), L(-e, 0, b))), L(L(c, -f, 0), L(f, c, 0), L(0, 0, 1)));
}
V extent(const V& m) { if (in("glb", m)) return L(.5, .2, .5); const V p = points(m); return each(range(3), [&](V i) { return most(row_at(p, i))-least(row_at(p, i)); }); }
V centre(const V& m, const V& pos) { if (in("glb", m)) return pos; const V p = points(m); return each(range(3), [&](V i) { return pos[i]+(most(row_at(p, i))+least(row_at(p, i)))/2; }); }

V Book::part_(Args a) {
    const V id = a("id"), name = a("name"), group = a("group"); V mass = a("mass"); const V pos = a("pos"), mesh = a("mesh"), needs = a("needs", L()), parent = a("parent", ""), rot = a("rot", L(0, 0, 0)), explode = a("explode", V());
    V variants = a("variants", V()), standard = a("default", V()); const V body = a("body", "chassis"), size = a("size", V()), com = a("com", V()), data = a("data", V()); a.done();
    if (in(id, parts)) throw std::invalid_argument("Duplicate part "+id.s());
    if (!variants) variants = L(L("standard", "Standard", mass, "", D()));
    variants = each(variants, [&](V v) { return D("id"_k = v[0], "name"_k = v[1], "mass"_k = round(v[2], 4), "note"_k = v[3], "data"_k = D(rest(data ? data : D()), rest(v[4]))); });
    if (!standard) standard = variants[0]["id"];
    mass = first(collect([&](V& out) { for (const V& v : iter(variants)) if (v["id"] == standard) out.append(v["mass"]); }));
    parts.set(id, D("id"_k = id, "name"_k = name, "group"_k = group, "mass"_k = mass, "parent"_k = parent, "pos"_k = r5(pos), "rot"_k = copy(rot), "mesh"_k = mesh, "explode"_k = copy(explode ? explode : L(0, .3, 0)), "needs"_k = copy(needs),
                    "fasteners"_k = L(), "variants"_k = variants, "default"_k = standard, "body"_k = body));
    if ((size || com) && !in("glb", mesh)) stated.set(id, true);
    box.set(id, L(size ? size : extent(mesh), copy(com ? com : centre(mesh, pos)))); return id;
}
V Book::screw_(Args a) {
    const V part = a("part"), onto = a("onto"), pos = a("pos"), axis = a("axis"), thread = a("thread"), length = a("length"), name = a("name", "Bolt"), grade = a("grade", "10.9"), head = a("head", "hex"), lock = a("lock", "none"), load = a("load", .6);
    const V joint = a("joint", V()), system = a("system", V()); V id = a("id", V()); const V turns = a("turns", V()); V size = a("size", V()); a.done();
    const V p = parts[part], n = count.get(part, 0)+1; count.set(part, n);
    if (!id) id = F(part, ".s", n);
    if (in(id, screws)) throw std::invalid_argument("Duplicate fastener "+id.s());
    const V c = threads::constants(thread, grade, length), pitch = c[0], d = c[1], low = c[2], high = c[3], per = c[4], room = c[5], k = threads::torque_constants(d, pitch)[0];
    if (!size) { const int m = int(d.d()); size = head == "socket" ? threads::THREADS[thread][2] : head == "torx" ? V(m == 4 ? 20 : m == 5 ? 25 : m == 6 ? 30 : m == 8 ? 40 : 45) : head == "cross" ? V(2) : threads::THREADS[thread][1]; }
    V torque = k*load*low; torque = torque < 20 ? round(torque, 1) : round(torque);
    screws.set(id, D("id"_k = id, "name"_k = name, "part"_k = part, "onto"_k = onto, "pos"_k = r5(pos), "axis"_k = r5(unit(axis)), "thread"_k = thread, "pitch"_k = pitch, "diameter"_k = d, "grade"_k = grade, "head"_k = head, "size"_k = size, "length"_k = length,
                     "turns"_k = turns ? turns : max(3, round(min(length, 1.4*d)/pitch)), "torque"_k = torque, "clampPerTurn"_k = round(per), "nut"_k = round(k/d*1e3, 5), "yield"_k = round(low), "ultimate"_k = round(high), "breakTurns"_k = round(room, 4),
                     "lock"_k = lock, "joint"_k = joint, "system"_k = system));
    p["fasteners"].append(id); if (onto != part && !in(onto, p["needs"])) p["needs"].append(onto);
    return id;
}
V Book::ring_(Args g) {
    const V part = g("part"), onto = g("onto"), centre = g("centre"), axis = g("axis"), radius = g("radius"), count = g("count"), thread = g("thread"), length = g("length"), start = g("start", 0.), k = g.rest(); g.done();
    const V a = unit(axis), u = abs(a[2]) < .9 ? unit(L(a[1], -a[0], 0)) : L(1, 0, 0), w = L(a[1]*u[2]-a[2]*u[1], a[2]*u[0]-a[0]*u[2], a[0]*u[1]-a[1]*u[0]);
    return each(range(count), [&](V i) { const V t = start+TAU*i/count, c = cos(t)*radius, s = sin(t)*radius; return screw(part, onto, each(range(3), [&](V j) { return centre[j]+u[j]*c+w[j]*s; }), axis, thread, length, rest(k)); });
}
V Book::spots_(Args a) {
    const V part = a("part"), onto = a("onto"), places = a("places"), axis = a("axis"), thread = a("thread"), length = a("length"), k = a.rest(); a.done();
    return each(places, [&](V p) { const V own = slice(p, 3); return screw(part, onto, slice(p, 0, 3), axis ? axis : own ? own : L(copysign(1, p[0]), 0, 0), thread, length, rest(k)); });
}
V Book::adjust_(Args a) {
    const V id = a("id"), name = a("name"), part = a("part"), pos = a("pos"), axis = a("axis"), kind = a("kind"), unit_ = a("unit_"), low = a("low"), high = a("high"), step = a("step"), standard = a("default"), lock = a("lock", V()); a.done();
    if (in(id, adjusters)) throw std::invalid_argument("Duplicate adjuster "+id.s());
    adjusters.set(id, D("id"_k = id, "name"_k = name, "part"_k = part, "pos"_k = r5(pos), "axis"_k = r5(unit(axis)), "kind"_k = kind, "unit"_k = unit_, "min"_k = low, "max"_k = high, "step"_k = step, "default"_k = standard, "lock"_k = lock)); return id;
}
V Book::gauge_(Args a) {
    const V id = a("id"), name = a("name"), part = a("part"), tool = a("tool"), unit_ = a("unit_"), low = a("low"), high = a("high"), step = a("step"), on = a("on", L()), off = a("off", L()), change = a("change", V()), gain = a("gain", V()), effect = a("effect", V()); a.done();
    const V g = D("id"_k = id, "name"_k = name, "part"_k = part, "tool"_k = tool, "unit"_k = unit_, "low"_k = low, "high"_k = high, "step"_k = step, "on"_k = copy(on), "off"_k = copy(off), "change"_k = change);
    if (gain) g.set("gain", gain);
    if (effect) g.set("effect", effect);
    gauges.set(id, g); return id;
}
void Book::check() {
    for (const V& p : iter(parts.values())) for (const V& n : iter(p["needs"])) if (!in(n, parts)) throw std::invalid_argument(text(p["id"])+" needs unknown part "+text(n));
    for (const V& s : iter(screws.values())) if (!in(s["onto"], parts)) throw std::invalid_argument(text(s["id"])+" goes into unknown part "+text(s["onto"]));
    for (const V& a : iter(adjusters.values())) if (!in(a["part"], parts) || (a["lock"] && !in(a["lock"], screws))) throw std::invalid_argument("Bad adjuster "+text(a["id"]));
    // Fitted after the parts whose screws they would cover.
    const V LAST = L("disc", "bell", "caliper", "pad_outer", "pad_inner", "brake_hose", "shift_forks", "climate_compressor", "rim", "tyre");
    const auto many = [](const V& name, int n) { return each(range(1, n+1), [&](V i) { return F(name, ".", i); }); };
    // Goes on straight after this part, as in a workshop.
    V after = L(); for (const V& n : iter(range(1, 9))) after.append(F("core_plug.", n));
    after = after+many("oil_jet", 8)+many("oil_plug", 3); for (const char* s : {"l", "r"}) for (const int n : {1, 2}) after.append(F("head_dowel.", s, n));
    const V NEXT = D("block"_k = after, "crankshaft"_k = many("main_cap", 5));
    // Goes on before this part, though the part could do without: all rods are bolted to the crank before the first head closes a bank.
    const V FIRST = D(field("head_gasket.l", many("rod_cap", 8)), field("head_gasket.r", many("rod_cap", 8))), done = D(); order = L();
    const std::function<void(const V&, const V&)> visit = [&](const V& id, const V& path) {
        if (in(id, done)) return;
        if (in(id, path)) throw std::invalid_argument("Parts need each other: "+text(id));
        for (const V& n : iter(parts[id]["needs"]+FIRST.get(id, L()))) visit(n, path+L(id));
        done.set(id, true); order.append(id); for (const V& n : iter(NEXT.get(id, L()))) visit(n, path);
    };
    for (const bool late : {false, true}) for (const V& id : iter(parts)) if (in(id.split(".")[0], LAST) == late) visit(id, L());
}
Json Book::json() const {
    V variants = L(); for (const V& p : iter(parts.values())) for (const V& v : iter(p["variants"])) variants.append(D(rest(v), "part"_k = p["id"]));
    return D("parts"_k = each(order, [&](V i) { return parts[i]; }), "variants"_k = variants, "fasteners"_k = screws.values(), "adjusters"_k = adjusters.values(), "tools"_k = tools, "gauges"_k = gauges.values(), "groups"_k = groups).json();
}
const Book& book() {
    static const Book* const one = [] {
        auto* b = new Book; tool_board(*b); chassis::chassis(*b); running::running(*b); power::power(*b); service::service(*b);
        for (const V& p : iter(b->parts.values())) { p.pop("on", V()); p.set("needs", unique(collect([&](V& out) { for (const V& n : iter(p["needs"])) if (n != p["id"]) out.append(n); }))); }
        b->check(); const Json places = Json::parse(must_read(folders().game/"parts/places.json"));
        for (const auto& [id, at] : places.fields_()) b->screws[id].set("pos", L(number(at[0]), number(at[1]), number(at[2])));
        return b;
    }();
    return *one;
}
}
