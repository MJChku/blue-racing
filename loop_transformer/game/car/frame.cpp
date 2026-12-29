#include "frame.hpp"
#include "../base/num.hpp"
#include "book/geometry.hpp"
#include "book/materials.hpp"
#include <cmath>
#include <map>

namespace game::car {
namespace geo = book::geometry;
const Metal& metal(const std::string& name) {
    static const auto all = [] { std::map<std::string, Metal> m; for (const auto& [k, v] : book::materials::MATERIALS.f().fields) m[k.s()] = {v[0].d(), v[1].d(), v[2].d(), v[3].d(), v[4].d()}; return m; }(); return all.at(name);
}
const Hard& hard(int k) {
    static const auto all = [] {
        std::array<Hard, 4> h; for (int c = 0; c < 4; c++) { const V v = geo::corner(c); Hard& x = h[size_t(c)]; for (int i = 0; i < 5; i++) { x.inner[size_t(i)] = vec(v[0][i]); x.outer[size_t(i)] = vec(v[1][i]); } x.wheel = vec(v[2]); x.top = vec(v[3]); x.bottom = vec(v[4]); x.fraction = v[5].d(); } return h;
    }(); return all[size_t(k)];
}
const Shape& body() {
    static const Shape s = [] { Shape b{{geo::HALF_TRACK[0].d(), geo::HALF_TRACK[1].d()}, geo::AXLE.d(), geo::WHEEL_Y.d(), geo::HALF_BODY.d(), geo::NOSE.d(), geo::TAIL.d(), geo::ROOF.d(), geo::FLOOR.d(), geo::ARB_LINK.d(), {}}; for (const V& p : geo::OUTLINE.r()) b.outline.push_back({p[0].d(), p[1].d()}); return b; }(); return s;
}
Section section(int i, const std::string& variant, double weak) { const Metal m = metal(variant == "steel" ? "chromoly" : variant); return {geo::RODS[i].d(), geo::WALL[variant].d(), m.young, m.yield*weak}; }
int link_of(const std::string& kind) { for (int i = 0; i < 5; i++) if (kind == LINKS[i]) return i; return -1; }
// The same law as Column in physics/solid.hpp, which bends the links while driving: a straight tube buckles at the Johnson or Euler load
// of a strut that is L/1000 out of true, and one that a crash has shortened by d gives way when its bow reaches the plastic moment.
std::array<double, 3> rod(int axle, int i, const std::string& variant, double shortened, double weak) {
    const V ends = (axle == 0 ? geo::FRONT : geo::REAR)[i]; const Vec a = vec(ends[0]), o = vec(ends[1]); const double L = dist(a.data(), o.data()); const auto [r, wall, E, limit] = section(i, variant, weak);
    const double A = PI*(r*r-(r-wall)*(r-wall)), I = PI/4*(power(r, 4)-power(r-wall, 4)), euler = power(PI, 2)*E*I/(L*L), squash = A*limit;
    double onset = euler <= squash/2 ? euler : squash*(1-squash/(4*euler)); const double s = squash+euler*(1+L/1000*A*r/I); onset = std::min(onset, 2*squash*euler/(s+std::sqrt(s*s-4*squash*euler)));
    if (shortened > 0) onset = std::min(onset, limit*4/3*(power(r, 3)-power(r-wall, 3))/std::sqrt(shortened*(2*L-shortened)/4));
    static const double steel = book::materials::ULTIMATE["chromoly"].d(), titanium = book::materials::ULTIMATE["titanium"].d(); return {onset, (variant == "steel" ? steel : titanium)*weak*A, L};
}
}
