#include "solids.hpp"
#include "../base/num.hpp"
#include <cmath>

namespace game::car {
using book::L;
Mat operator*(const Mat& a, const Mat& b) { Mat o; for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) o.m[i][j] = std::fma(a.m[i][2], b.m[2][j], std::fma(a.m[i][1], b.m[1][j], a.m[i][0]*b.m[0][j])); return o; }
Vec operator*(const Mat& a, const Vec& v) { Vec o; for (int i = 0; i < 3; i++) o[size_t(i)] = std::fma(a.m[i][2], v[2], std::fma(a.m[i][0], v[0], a.m[i][1]*v[1])); return o; }
Mat turned(const Mat& a) { Mat o; for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) o.m[i][j] = a.m[j][i]; return o; }
Mat rotation(const Vec& r) {
    const double a = std::cos(r[0]), b = std::cos(r[1]), c = std::cos(r[2]), d = std::sin(r[0]), e = std::sin(r[1]), f = std::sin(r[2]);
    return Mat{{{1,0,0},{0,a,-d},{0,d,a}}}*Mat{{{b,0,e},{0,1,0},{-e,0,b}}}*Mat{{{c,-f,0},{f,c,0},{0,0,1}}};
}
double length(const Vec& v) { return std::sqrt(dot(v, v)); }
std::vector<Matter> block(const Vec& s, const Vec& at, double density) { return {{0, density, at[0], at[1], at[2], 1, 0, 0, 0, 1, 0, s[0], s[1], s[2]}}; }
std::vector<Matter> bar(const Vec& a, const Vec& b, double r, double density) { const double l = length(b-a); const Vec c = (a+b)/2, d = (b-a)/l; return {{1, density, c[0], c[1], c[2], 0, 0, 0, d[0], d[1], d[2], r, 0, l}}; }
namespace {
using Shapes = std::vector<Solid>;
Vec row(const Mat& m, int i) { return {m.m[i][0], m.m[i][1], m.m[i][2]}; }
Mat rows(const Vec& a, const Vec& b, const Vec& c) { return {{{a[0], a[1], a[2]}, {b[0], b[1], b[2]}, {c[0], c[1], c[2]}}}; }
const Mat& axes(const std::string& k) { static const Mat x = rotation({0, 0, -PI/2}), z = rotation({PI/2, 0, 0}); return k == "x" ? x : k == "z" ? z : ONE; }
Matter matter_row(double kind, double density, const Vec& a, const Vec& b, const Vec& c, const Vec& s) { return {kind, density, a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2], s[0], s[1], s[2]}; }
Solid box(const Vec& size, const Vec& at = {}, const Mat& turn = ONE) {
    Solid s; s.is = Solid::Box; s.half = size/2; s.at = at; s.turn = turn; const Mat t = turned(turn); s.matter = {matter_row(0, 1., at, row(t, 0), row(t, 1), size)}; return s;
}
Solid cylinder(double r, double l, double inner = 0., const Vec& at = {}, const Vec& along = {0, 1, 0}) {
    Solid s; s.is = Solid::Cylinder; s.at = at; s.along = along/length(along); s.r = r; s.l = l; s.matter = {matter_row(1, 1., at, {}, s.along, {r, inner, l})}; return s;
}
Solid between(const Vec& a, const Vec& b, double r, double inner = 0.) { return cylinder(r, length(b-a), inner, (a+b)/2, b-a); }
std::vector<Vec> places(const V& l) { std::vector<Vec> out; for (const V& p : l.r()) out.push_back(vec(p)); return out; }
std::vector<Vec> curve(std::vector<Vec> p, int n = 16) {               // centripetal Catmull-Rom through the points, as THREE.CatmullRomCurve3
    if (p.size() == 2) return p;
    p.insert(p.begin(), 2*p[0]-p[1]); p.push_back(2*p.back()-p[p.size()-2]); std::vector<Vec> out;
    const auto mixed = [](const Vec& x, const Vec& y, double s, double e, double u) { return (x*(e-u)+y*(u-s))/(e-s); };
    for (size_t i = 1; i+2 < p.size(); i++) {
        double t[4] = {0.}; for (size_t j = 0; j < 3; j++) t[j+1] = t[j]+power(std::max(length(p[i+j]-p[i+j-1]), 1e-6), .5);
        const double step = (t[2]-t[1])/n;
        for (int k = 0; k < n; k++) {
            const double u = k*step+t[1]; Vec a[3], b[2];
            for (size_t j = 0; j < 3; j++) a[j] = mixed(p[i-1+j], p[i+j], t[j], t[j+1], u);
            for (size_t j = 0; j < 2; j++) b[j] = mixed(a[j], a[j+1], t[j], t[j+2], u);
            out.push_back(mixed(b[0], b[1], t[1], t[2], u));
        }
    }
    out.push_back(p[p.size()-2]); return out;
}
Solid pipe(const std::vector<Vec>& q, double r) {
    Solid s; for (size_t i = 0; i+1 < q.size(); i++) { const Vec v = q[i+1]-q[i]; const double l = std::sqrt(dot(v, v)); if (l > 1e-5) s.matter.push_back(cylinder(r, l, 0, q[i]+v/2, v).matter[0]); } return s;
}
struct Slab { double wide, deep, over, across; };
Solid bent(const std::vector<Slab>& slabs, double R, double a, const Vec& at, size_t flat, size_t up, int n = 8) {      // slabs bent round the radius R through the angle a to each side, as n blocks each. `flat` is the axis they are bent about and `up` the one that points along the other way from the middle
    Solid s;
    for (int i = 0; i < n; i++) {
        const double t = a*(double(2*i+1)/n-1); Vec x{}, r{}; x[flat] = 1.; r[flat == 0 ? 1 : 2] = flat == 0 ? std::cos(t) : -std::cos(t); r[up] = std::sin(t);
        for (const Slab& q : slabs) s.matter.push_back(box({q.wide, q.deep, 2*a/n*(R+q.over)}, at+x*q.across+r*(R+q.over), turned(rows(x, r, cross(x, r)))).matter[0]);
    }
    return s;
}
std::vector<Vec> line(const V& m) {
    if (const V p = m.get("path")) return places(p);
    if (!m.get("from").none()) return {vec(m["from"]), vec(m["to"])};
    const double l = m.get("length", .3).d(); return {{0, -l/2, 0}, {0, l/2, 0}};
}
Shapes shapes(const V& m) {
    const std::string s = m["shape"].s(); const auto g = [&](const char* k, double other) { return m.get(k, other).d(); }; const auto word = [&](const char* k, const char* other) { const V v = m.get(k, other); return v.none() ? std::string() : v.s(); };
    const Vec size = vec(m.get("size", L(.1, .1, .1))); const double w = size[0], h = size[1], d = size[2], r = g("radius", .05), l = g("length", .2), q = g("inner", 0); const bool sized = !m.get("size").none();
    if (s == "plate" || ((s == "box" || s == "pad" || s == "tank" || s == "battery") && sized)) return {box({w, h, d})};
    if (s == "tank") return {cylinder(r, l)};
    if (s == "bracket") {
        const double t = std::min({w, h, d})*.16; Shapes out{box({w, t, d}, {0, -h/2+t/2, 0}), box({t, h, d}, {-w/2+t/2, 0, 0})}; if (word("bend", "") == "u") out.push_back(box({t, h, d}, {w/2-t/2, 0, 0})); return out;
    }
    if (s == "housing") {
        const int n = int(g("ribs", 4)); Shapes out{box({w*.92, h*.92, d*.94})};
        for (int i = 0; i < n; i++) { const double z = ((i+.5)/n-.5)*d*.84; out.push_back(box({w, h*.8, d*.018}, {0, 0, z})); out.push_back(box({w*.78, h, d*.018}, {0, 0, z})); }
        if (m.get("flange", true)) for (const int e : {-1, 1}) out.push_back(box({w, h, d*.035}, {0, 0, e*d*.48}));
        return out;
    }
    if (s == "block") {
        const double a = g("bank", 90)*PI/360, n = h*.52; Shapes out{box({w*.5, h*.52, d}, {0, -h*.2, 0}), box({w*.62, h*.06, d*1.02}, {0, -h*.44, 0}), cylinder(h*.15, d*1.03, 0, {0, -h*.26, 0}, {0, 0, 1})};
        for (const int e : {-1, 1}) out.push_back(box({w*.36, n*.9, d*.96}, {e*std::sin(a)*n*.52, std::cos(a)*n*.52, 0}, rotation({0, 0, -e*a})));
        return out;
    }
    if (s == "head") { Shapes out{box({w, h*.55, d}, {0, -h*.2, 0}), box({w*.56, h*.3, d*.95}, {0, h*.2, 0})}; for (const int e : {-1, 1}) out.push_back(cylinder(h*.24, d*.97, 0, {e*w*.24, h*.12, 0}, {0, 0, 1})); return out; }
    if (s == "rod") {
        const std::vector<Vec> p = line(m); Shapes out{p.size() == 2 ? between(p[0], p[1], r) : pipe(curve(p), r)}; const size_t n = p.size(); const std::string ends = word("ends", "");
        if (ends == "eye") for (const auto& [a, b] : {std::pair(p[0], p[1]), std::pair(p[n-1], p[n-2])}) { const Vec v = (a-b)/length(a-b); out.push_back(cylinder(r*2.1, r*1.9, r*.55, a, std::fabs(v[1]) > .8 ? Vec{0, 0, 1} : Vec{0, 1, 0})); }
        if (ends == "ball") for (const Vec& a : {p[0], p[n-1]}) out.push_back(pipe({a, a+Vec{1e-6, 1e-6, 1e-6}}, r*1.5));
        return out;
    }
    if (s == "tube") { const std::vector<Vec> p = line(m); if (p.size() > 2) return {pipe(curve(p), r)}; return {between(p[0], p[1], r, g("inner", r*.82))}; }
    if (s == "hose") {
        std::vector<Vec> p = line(m); if (p.size() == 2) { Vec c; for (size_t i = 0; i < 3; i++) c[i] = (p[0][i]+p[1][i])/2-(i == 1 ? g("sag", .03) : 0); p.insert(p.begin()+1, c); }
        return {pipe(curve(p), r)};
    }
    if (s == "pipe") {
        const std::vector<Vec> p = line(m); Shapes out{pipe(curve(p), r)}; const size_t n = p.size();
        if (m.get("flange", true)) for (const auto& [a, b] : {std::pair(p[0], p[1]), std::pair(p[n-1], p[n-2])}) out.push_back(cylinder(r*1.45, r*.28, 0, a-(a-b)/length(a-b)*r*.14, a-b));
        return out;
    }
    if (s == "upright") {
        const double b = g("bore", .045); Solid web; const auto add = [&](const Solid& x) { web.matter.insert(web.matter.end(), x.matter.begin(), x.matter.end()); };
        add(box({w*.42, h, d*.32}));                                   // the web without what its three slabs share, less the bore
        for (const auto& [k, a, c] : {std::array{.78, .32, .55}, std::array{.4, .55, .96}}) for (const int e : {-1, 1}) add(box({w*.42, h*k, d*(c-a)/2}, {0, 0, e*d*(a+c)/4}));
        Solid hole = cylinder(b, w*.42, 0, {}, {1, 0, 0}); hole.matter[0][1] = -1.; add(hole);
        Shapes out{web, cylinder(b*1.42, w*.95, b, {}, {1, 0, 0})}; for (const int e : {-1, 1}) out.push_back(cylinder(w*.22, h*.09, w*.09, {0, e*h*.465, 0})); return out;
    }
    if (s == "shaft") {
        Shapes out{cylinder(r, l)};
        if (word("joints", "") == "cv") for (const int e : {-1, 1}) out.push_back(cylinder(r*2.9, r*3.4, 0, {0, e*(l/2-r*1.7), 0}));
        if (word("joints", "spline") == "spline") for (const int e : {-1, 1}) out.push_back(cylinder(r, r*2.4, 0, {0, e*(l/2+r*.9), 0}));
        return out;
    }
    if (s == "spring") return {cylinder(r+g("wire", .006), l, r-g("wire", .006))};
    if (s == "damper") {
        Shapes out{cylinder(r*1.05, l*.5, 0, {0, -.2*l, 0}), cylinder(g("rod", .008), l*.44, 0, {0, l*.26, 0})}; for (const int e : {-1, 1}) out.push_back(cylinder(r*.72, r*.85, r*.24, {0, e*(l/2-r*.4), 0}, {1, 0, 0}));
        if (m.get("reservoir")) out.push_back(cylinder(r*.8, l*.34, 0, {r*2.2, -.22*l, 0}));
        return out;
    }
    if (s == "disc") return {cylinder(g("radius", .19), g("width", .034), g("inner", .11))};
    if (s == "ring") return {cylinder(r, g("width", .01), g("inner", r*.8))};
    if (s == "gear") return {cylinder(r, g("width", .02), g("inner", .015))};
    if (s == "bearing") return {cylinder(r, g("width", .02), q)};
    if (s == "belt") {
        const double t = g("thickness", .005); if (m.get("path").none()) return {cylinder(r+t/2, g("width", .02), r-t/2, {}, {0, 0, 1})};
        std::vector<Vec> p = places(m["path"]); p.push_back(p[0]); return {pipe(curve(p), t*2)};
    }
    if (s == "caliper") {
        const double R = g("radius", .19), a = std::min(1.2, d/2/R); return {bent({{w*.30, h*.89, -h*.005, -1*w*.34}, {w*.30, h*.89, -h*.005, 1*w*.34}, {w*.38, h*.25, h*.425, 0.}}, R, a, {0, -R, 0}, 0, 2)};
    }
    if (s == "turbo") {
        Shapes out; for (const int e : {-1, 1}) out.push_back(cylinder(r*1.15, r*.85, 0, {0, e*r*.95, 0}));
        out.push_back(cylinder(r*.42, r*1.4)); out.push_back(cylinder(r*.62, r*.7, 0, {0, r*1.5, 0}));
        for (const int e : {-1, 1}) { out.push_back(cylinder(r*.46, r*.8, 0, {r*1.14, e*r*.95, -r*.36}, {0, 0, 1})); out.push_back(cylinder(r*.6, r*.09, 0, {r*1.14, e*r*.95, -r*.76}, {0, 0, 1})); }
        return out;
    }
    if (s == "radiator") return {box({w, h, d})};
    if (s == "wing") return {box({g("span", 0), g("thickness", 0), g("chord", 0)}, {}, rotation({g("pitch", 0), 0, 0}))};
    if (s == "tyre") return {cylinder(g("radius", 0), g("width", 0)*.98, g("inner", 0))};
    if (s == "rim") { const double b = g("width", 0); return {cylinder(r*1.045, b, r*.865), cylinder(r*.93, b*.10, r*.16, {0, b*.25, 0}), cylinder(r*.29, b*.16, .030, {0, b*.23, 0})}; }
    if (s == "arch") { const double a = radians(g("angle", 200))/2, t = g("thickness", .004); return {bent({{g("width", 0), t, -t/2, 0.}}, r, a, {}, 1, 0)}; }
    if (s == "sheet" || s == "post") {
        const std::string plane = word("plane", "zy"); const size_t u = plane == "xz" ? 0 : 2, v = plane == "xz" ? 2 : 1, k = plane == "xz" ? 1 : 0; const double t = m["thickness"].d()/2;
        std::vector<Vec> flat; for (const V& p : m["outline"].r()) { Vec x{}; x[u] = p[0].d(); x[v] = p[1].d(); flat.push_back(x); }
        std::vector<double> up; Sum all; for (size_t i = 1; i+1 < flat.size(); i++) { up.push_back(cross(flat[i]-flat[0], flat[i+1]-flat[0])[k]); all.add(up.back()); }
        const double way = all.value() > 0 ? 1 : -1; Solid out;        // a fan of triangles from one corner; where the outline turns inward they count negative
        for (size_t i = 0; i < up.size(); i++) if (up[i] != 0.) out.matter.push_back(matter_row(2, up[i]*way > 0 ? 1. : -1., flat[0], flat[i+1], flat[i+2], {2*t, 0., 0.}));
        return {out};
    }
    if (s == "ramp") {
        const V& q2 = m["profile"]; Solid out;
        for (size_t i = 0; i+1 < q2.r().size(); i++) {
            const double y = q2[i][0].d(), z = q2[i][1].d(), dy = q2[i+1][0].d()-y, dz = q2[i+1][1].d()-z, b = hypot(dy, dz);
            out.matter.push_back(box({m["width"].d(), m["thickness"].d(), b}, {0, y+dy/2, z+dz/2}, Mat{{{1, 0, 0}, {0, dz/b, dy/b}, {0, -dy/b, dz/b}}}).matter[0]);
        }
        return {out};
    }
    throw std::invalid_argument("No solid for "+s);
}
}
std::vector<Piece> pieces(const V& mesh) {
    std::vector<Piece> out;
    const std::function<void(const V&, Vec)> add = [&](const V& m, Vec at) {
        if (const V& shell = m.get("shell")) return add(shell, at);        // one closed cover for what it meets on the road
        at = at+vec(m.get("at", L(0, 0, 0)));
        if (m["shape"].s() == "group") { for (const V& x : m["parts"].r()) if (!x.get("arm")) add(x, at); return; }
        const Mat& axis = axes(m.get("axis", "y").s()); for (Solid& f : shapes(m)) out.push_back({std::move(f), axis, at});
    };
    add(mesh, {}); return out;
}
std::vector<Matter> matter(const V& part) {
    const Mat turn = rotation(vec(part["rot"])); const Vec pos = vec(part["pos"]); std::vector<Matter> out;
    const std::function<void(const V&, Vec)> add = [&](const V& m, Vec at) {
        at = at+vec(m.get("at", L(0, 0, 0)));
        if (m["shape"].s() == "group") { for (const V& x : m["parts"].r()) if (!x.get("extra")) add(x, at); return; }
        const Mat R = turn*axes(m.get("axis", "y").s()); const auto move = [&](const Vec& p) { return turn*at+R*p+pos; };
        for (const Solid& f : shapes(m)) for (const Matter& x : f.matter) {
            const Vec a = move({x[2], x[3], x[4]}), b{x[5], x[6], x[7]}, c{x[8], x[9], x[10]}; out.push_back(matter_row(x[0], x[1], a, x[0] == 2 ? move(b) : R*b, x[0] == 2 ? move(c) : R*c, {x[11], x[12], x[13]}));
        }
    };
    const V& mesh = part["mesh"]; const V& shell = mesh.get("shell"); add(shell ? shell : mesh, {}); return out;
}
}
