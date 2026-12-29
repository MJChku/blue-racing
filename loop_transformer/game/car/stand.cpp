#include "stand.hpp"
#include "../base/num.hpp"

namespace game::car {
namespace {
constexpr int N = 9, ROW = 10;
constexpr double LEVELS[N] = {-.06, -.04, -.02, -.01, 0., .01, .02, .04, .06};          // wheel travel relative to the chassis, m, bump positive
using Turn = std::array<Vec, 3>;                                       // rows
double length(const Vec& a) { return std::sqrt(dot(a, a)); }
Vec at3(const double* p) { return {p[0], p[1], p[2]}; }
Vec turned(const Turn& r, const Vec& v) { return {dot(r[0], v), dot(r[1], v), dot(r[2], v)}; }
Turn turned(const Turn& a, const Turn& b) { Turn o; for (size_t i = 0; i < 3; i++) for (size_t j = 0; j < 3; j++) o[i][j] = a[i][0]*b[0][j]+a[i][1]*b[1][j]+a[i][2]*b[2][j]; return o; }
Turn rotation(const Vec& r) {
    const double a = length(r); if (a < 1e-12) return {{{1, 0, 0}, {0, 1, 0}, {0, 0, 1}}};
    const auto [x, y, z] = r/a; const double c = std::cos(a), s = std::sin(a), d = 1-c;
    return {{{c+x*x*d, x*y*d-z*s, x*z*d+y*s}, {y*x*d+z*s, c+y*y*d, y*z*d-x*s}, {z*x*d-y*s, z*y*d+x*s, c+z*z*d}}};
}
// A x = b with the largest pivot of each column; b may have several columns.
template<size_t K, size_t M> void solve(std::array<std::array<double, K>, K> A, std::array<std::array<double, M>, K>& b) {
    for (size_t i = 0; i < K; i++) {
        size_t p = i; for (size_t j = i+1; j < K; j++) if (std::fabs(A[j][i]) > std::fabs(A[p][i])) p = j;
        if (A[p][i] == 0.) throw std::invalid_argument("Singular matrix");
        std::swap(A[i], A[p]); std::swap(b[i], b[p]);
        for (size_t j = i+1; j < K; j++) { const double f = A[j][i]/A[i][i]; if (f == 0.) continue; for (size_t k = i; k < K; k++) A[j][k] -= f*A[i][k]; for (size_t k = 0; k < M; k++) b[j][k] -= f*b[i][k]; }
    }
    for (size_t i = K; i-- > 0;) for (size_t k = 0; k < M; k++) { double x = b[i][k]; for (size_t j = i+1; j < K; j++) x -= A[i][j]*b[j][k]; b[i][k] = x/A[i][i]; }
}
template<size_t K> double largest(const std::array<double, K>& l) { double m = 0.; for (const double x : l) if (!(std::fabs(x) <= m)) m = std::fabs(x); return m; }          // nan when there is one
using Six = std::array<double, 6>;
// Pose of an upright held by five links with its wheel centre at a given travel: shift and rotation vector about the design wheel centre. Newton's method on six equations.
Six upright(const Vec* inner, const Vec* outer, const double* reach, const Vec& wheel, double travel, Six q) {
    for (int n = 0; n < 25; n++) {
        const Turn R = rotation({q[3], q[4], q[5]}); std::array<Six, 6> J{}; std::array<std::array<double, 1>, 6> f; Six off;
        for (size_t i = 0; i < 5; i++) {
            const Vec arm = turned(R, outer[i]-wheel), d = wheel+Vec{q[0], q[1], q[2]}+arm-inner[i]; const double l = length(d); off[i] = l-reach[i]; const Vec u = d/l, m = cross(arm, u);
            J[i] = {u[0], u[1], u[2], m[0], m[1], m[2]};
        }
        off[5] = q[1]-travel; J[5][1] = 1.;
        if (largest(off) < 1e-11) {
            for (const double x : q) if (!std::isfinite(x)) throw std::invalid_argument("The links cannot close");
            if (largest(Vec{q[3], q[4], q[5]}) > .6) throw std::invalid_argument("The links cannot close");
            return q;
        }
        for (size_t i = 0; i < 6; i++) f[i][0] = off[i];
        solve(J, f); for (size_t i = 0; i < 3; i++) q[i] -= f[i][0];
        // The rotation is stepped on the left, so compose it.
        const Turn S = turned(rotation({-f[3][0], -f[4][0], -f[5][0]}), R); const double t = std::acos(clip((S[0][0]+S[1][1]+S[2][2]-1)/2, -1., 1.));
        const Vec w = {S[2][1]-S[1][2], S[0][2]-S[2][0], S[1][0]-S[0][1]}, r = t < 1e-6 ? w/2 : w*t/(2*std::sin(t)); q[3] = r[0]; q[4] = r[1]; q[5] = r[2];
    }
    throw std::invalid_argument("The links cannot close");
}
using Row10 = std::array<double, ROW>;                                 // camber, toe, length of the coil, contact point x and z, height of the centre, steering axis x and z per m of height, where it meets the ground x and z
struct Curve {                                                         // of one corner over its travel
    std::array<Row10, N> fit; double side;                             // polynomials through all levels, highest power first
    Curve(const Spec& s, int k) {
        const size_t o = size_t(k); side = 1-2*(k%2); Vec inner[5], outer[5]; double reach[5]; const Vec wheel = at3(s.wheel_pos+3*k);
        for (size_t i = 0; i < 5; i++) { inner[i] = at3(s.link_in+15*o+3*i); outer[i] = at3(s.link_out+15*o+3*i); reach[i] = s.link_len[5*o+i]-s.link_set[5*o+i]; }
        if (k < 2) inner[4][0] += s.rack_offset[0];
        const Vec top = at3(s.coil_top+3*k), lo = (inner[0]+inner[1])/2, design = (outer[0]+outer[1])/2, off = at3(s.coil_bottom+3*k)-(lo+(design-lo)*s.coil_bottom_link[k]);          // the eye sits a fixed offset from the point on the arm
        static constexpr size_t ORDER[N] = {4, 3, 5, 2, 6, 1, 7, 0, 8}; std::array<Six, N> poses;          // from the middle outwards, each from the nearest that is known
        for (size_t n = 0; n < N; n++) {
            const double z = LEVELS[ORDER[n]]; Six q = {0., z, 0., 0., 0., 0.}; double best = HUGE_VAL;
            for (size_t m = 0; m < n; m++) if (const double d = std::fabs(LEVELS[ORDER[m]]-z); d < best) { best = d; q = poses[ORDER[m]]; }
            poses[ORDER[n]] = upright(inner, outer, reach, wheel, z, q);
        }
        const double lean = s.wheel_camber[k], turn = s.wheel_toe[k]; const Vec axle0 = {side*std::cos(lean)*std::cos(turn), -std::sin(lean), std::sin(turn)*std::cos(lean)};
        std::array<std::array<double, N>, N> V;
        for (size_t n = 0; n < N; n++) {
            const Six& q = poses[n]; const Turn R = rotation({q[3], q[4], q[5]}); const Vec a = turned(R, axle0), hub = wheel+Vec{q[0], q[1], q[2]}, centre = hub+turned(R, Vec{side*s.wheel_offset[k], 0., 0.}); Vec p[5];
            for (size_t i = 0; i < 5; i++) p[i] = hub+turned(R, outer[i]-wheel);
            // Camber negative with the top inward, toe positive with the front inward. The contact point lies down the wheel plane from the centre.
            Vec down = Vec{0., -1., 0.}+a*a[1]; down = down/length(down); const Vec eye = lo+((p[0]+p[1])/2-lo)*s.coil_bottom_link[k]+off, patch = centre+down*wheel[1];
            // Steering axis: the screw axis of the upright when only the tie rod changes length. Two links that meet in a point outside the upright steer about that point, so the ball joints alone do not give it.
            std::array<Six, 6> J{}; std::array<std::array<double, 1>, 6> m{}; for (size_t i = 0; i < 5; i++) { Vec u = p[i]-inner[i]; u = u/length(u); const Vec c = cross(p[i]-hub, u); J[i] = {u[0], u[1], u[2], c[0], c[1], c[2]}; }
            J[5][1] = 1.; m[4][0] = 1.; solve(J, m); const Vec v = {m[0][0], m[1][0], m[2][0]}, w = {m[3][0], m[4][0], m[5][0]}, on = hub+cross(w, v)/dot(w, w), hit = on+w*((patch[1]-on[1])/w[1]);
            fit[n] = {degrees(std::asin(clip(-a[1], -1., 1.))), degrees(std::atan2(a[2], a[0]*side)), length(top-eye), patch[0], patch[2], centre[1], w[0]/w[1], w[2]/w[1], hit[0], hit[2]};
            double x = 1.; for (size_t i = N; i-- > 0;) { V[n][i] = x; x *= LEVELS[n]; }
        }
        solve(V, fit);
    }
    Row10 at(double z) const { z = clip(z, -.07, .07); Row10 o{}; double x = 1.; for (size_t i = N; i-- > 0;) { for (size_t c = 0; c < ROW; c++) o[c] += x*fit[i][c]; x *= z; } return o; }
    Row10 slope(double z) const { z = clip(z, -.07, .07); Row10 o{}; double x = 1.; for (size_t i = N-1; i-- > 0;) { for (size_t c = 0; c < ROW; c++) o[c] += x*fit[i][c]*double(N-1-i); x *= z; } return o; }
};
double tyre_rate(const Spec& s, int k) {                               // vertical: 55 % of the cold rate follows the air pressure, as in the engine
    const double p = s.tyre_pressure[k]; if (p <= 0) return .45*s.tyre_carcass_rate[k];
    const double warm = (p+101325)*(s.tyre_temp[k]+273.15)/293.15-101325; return s.tyre_carcass_rate[k]*(.45+.55*warm/p);
}
double coil_force(const Spec& s, int k, double l, double play) {
    const double seat = s.spring_free[k]-(l+play-s.spring_seat[k]); double force = (s.spring_rate[k]+s.spring_rise[k]*std::max(0., seat))*std::max(0., seat);
    const double hit = dist(s.coil_top+3*k, s.coil_bottom+3*k)-l-s.stop_gap[k];
    if (hit > 0) force += s.stop_rate[k]*hit*(1+25*hit);
    if (l+play < s.coil_min[k]) force += 5e6*(s.coil_min[k]-l-play);
    if (l+play > s.coil_max[k]) force -= 5e6*(l+play-s.coil_max[k]);
    return force+s.damper_gas[k];
}
}
Sheet stand(const Spec& s, const Joints& joints) {                     // settles the car on a flat plate
    const auto parts = [&](int j) { return joints[size_t(j)].v[3]; };
    for (int k = 0; k < 4; k++) {
        bool held = parts(joint::wheel+k) > 0 && parts(joint::hub+k) > 0; for (int i = 0; i < 5; i++) held = held && parts(joint::link_in+5*k+i) > 0 && parts(joint::link_out+5*k+i) > 0;
        if (!held) throw std::invalid_argument("A wheel is not attached");
        if (s.spring_rate[k] <= 0 || parts(joint::coil_top+k) <= 0 || parts(joint::coil_bottom+k) <= 0) throw std::invalid_argument("A corner has no spring");
    }
    const Curve C[4] = {{s, 0}, {s, 1}, {s, 2}, {s, 3}}; double m = s.mass[0]+s.fuel[0]+s.driver_mass[0], hung[4], kt[4], support_[4][2]; bool linked[2];
    const Vec com = (at3(s.com)*s.mass[0]+at3(s.tank_pos)*s.fuel[0]+at3(s.driver_pos)*s.driver_mass[0])/m; m += sum(s.link_mass, s.link_mass+20)/2;
    for (int k = 0; k < 4; k++) {
        hung[k] = s.upright_mass[k]+s.wheel_mass[k]+sum(s.link_mass+5*k, s.link_mass+5*k+5)/2; kt[k] = tyre_rate(s, k);
        const auto &a = joints[size_t(joint::coil_top+k)].v, &b = joints[size_t(joint::coil_bottom+k)].v; support_[k][0] = std::min(a[0], b[0]); support_[k][1] = a[1]+b[1];
    }
    for (int a = 0; a < 2; a++) linked[a] = parts(joint::arb_link+2*a) > 0 && parts(joint::arb_link+2*a+1) > 0 && parts(joint::arb_mount+a) > 0;
    const auto coil = [&](int k, double l) { return support_[k][0]*coil_force(s, k, l, support_[k][1]); };
    using Four = std::array<double, 4>; using Seven = std::array<double, 7>;
    const auto forces = [&](const double* q) {                         // upward forces on the chassis for travel q of each corner
        Four F; double l[4]; for (int k = 0; k < 4; k++) l[k] = C[k].at(q[k])[2];
        for (int k = 0; k < 4; k++) { const double bar = linked[k/2] ? s.arb_rate[k/2]*(l[k^1]-l[k]+(k%2 ? -1 : 1)*s.arb_preload[k/2]) : 0.; F[size_t(k)] = -(coil(k, l[k])+bar)*C[k].slope(q[k])[2]; }
        return F;
    };
    Four load;
    const auto residual = [&](const Seven& x) {                        // chassis height, pitch (nose up), roll (left up), then the travels: the plate rises toward each wheel
        const Four F = forces(&x[3]); Seven f; double up = 0., lz = 0., lx = 0.;
        for (size_t k = 0; k < 4; k++) {
            const Row10 r = C[k].at(x[3+k]); load[k] = kt[k]*(s.tyre_radius[k]-(x[0]+x[1]*r[4]+x[2]*r[3]+r[5]));
            f[k] = (load[k]-hung[k]*G-F[k])/1e3; up += F[k]; lz += F[k]*(r[4]-com[2]); lx += F[k]*(r[3]-com[0]);
        }
        f[4] = (up-m*G)/1e3; f[5] = lz/1e3; f[6] = lx/1e3; return f;
    };
    Seven x{}; bool still = false;
    for (int n = 0; n < 40 && !still; n++) {
        const Seven f = residual(x); if ((still = largest(f) < 1e-7)) break;
        std::array<Seven, 7> J; std::array<std::array<double, 1>, 7> step;
        for (size_t i = 0; i < 7; i++) { Seven y = x; y[i] += 1e-6; const Seven g = residual(y); for (size_t j = 0; j < 7; j++) J[j][i] = (g[j]-f[j])/1e-6; step[i][0] = f[i]; }
        try { solve(J, step); } catch (const std::invalid_argument&) { throw std::invalid_argument("The car cannot stand"); }
        double most = 0.; for (const auto& a : step) most = std::max(most, std::fabs(a[0])); const double share = std::min(1., .03/std::max(1e-9, most)); for (size_t i = 0; i < 7; i++) x[i] -= step[i][0]*share;
    }
    if (!still) throw std::invalid_argument("The car cannot stand");
    for (const double l : load) if (l <= 0) throw std::invalid_argument("A wheel is off the ground");
    Sheet o; const double all = load[0]+load[1]+load[2]+load[3], *q = &x[3]; const auto each = [](const auto& f) { std::vector<double> l; for (int k = 0; k < 4; k++) l.push_back(f(k)); return l; };
    o.set("corner_weight", each([&](int k) { return load[size_t(k)]/G; })); o.set("total_mass", all/G); o.set("front_share", (load[0]+load[1])/all); o.set("left_share", (load[0]+load[2])/all); o.set("cross_share", (load[0]+load[3])/all);
    const auto ride = [&](double z) { return s.hull[1]+x[0]+x[1]*z; }; const double hung_all = hung[0]+hung[1]+hung[2]+hung[3]; Vec cg = com*m; for (int k = 0; k < 4; k++) cg = cg+at3(s.wheel_pos+3*k)*hung[k]; cg = cg/(m+hung_all);
    o.set("ride_front", ride(1.40)); o.set("ride_rear", ride(-1.40)); o.set("pitch", degrees(x[1])); o.set("roll", degrees(x[2])); o.set("cg", {cg[0], cg[1]+x[0], cg[2]}); o.set("travel", {q[0], q[1], q[2], q[3]});
    Row10 r[4], v[4]; double centre[4], stiff[4], motion[4], wheel[4]; for (int k = 0; k < 4; k++) { r[k] = C[k].at(q[k]); v[k] = C[k].slope(q[k]); }
    for (int k = 0; k < 4; k++) {
        centre[k] = v[k][3]*C[k].side*std::fabs(r[k][3]);              // roll centre: the contact point moves at right angles to its line to the instant centre
        stiff[k] = (coil(k, r[k][2]-5e-4)-coil(k, r[k][2]+5e-4))/1e-3; motion[k] = -v[k][2]; wheel[k] = stiff[k]*power(motion[k], 2);
    }
    o.set("camber", each([&](int k) { return r[k][0]-degrees(x[2])*C[k].side; })); o.set("toe", each([&](int k) { return r[k][1]; }));
    o.set("camber_gain", each([&](int k) { return v[k][0]*1e-3; })); o.set("bump_steer", each([&](int k) { return v[k][1]*1e-3; })); o.set("motion_ratio", each([&](int k) { return motion[k]; }));          // degrees per mm
    o.set("caster", each([&](int k) { return degrees(std::atan(-r[k][7])-x[1]); })); o.set("kingpin", each([&](int k) { return degrees(std::atan(-r[k][6]*C[k].side)); }));
    o.set("scrub", each([&](int k) { return (r[k][3]-r[k][8])*C[k].side; })); o.set("trail", each([&](int k) { return r[k][9]-r[k][4]; })); o.set("roll_centre", {(centre[0]+centre[1])/2, (centre[2]+centre[3])/2});
    o.set("wheel_rate", each([&](int k) { return wheel[k]; })); o.set("spring_load", each([&](int k) { return coil(k, r[k][2]); }));
    const Four F = forces(q); o.set("frequency", each([&](int k) { return std::sqrt(wheel[k]/std::max(1., F[size_t(k)]/G))/TAU; })); double roll[2], half[2];
    for (int a = 0; a < 2; a++) {
        half[a] = (r[2*a][3]-r[2*a+1][3])/2; const double bar = linked[a] ? 2*s.arb_rate[a]*power(motion[2*a], 2) : 0.; double w = 0.;
        for (const int k : {2*a, 2*a+1}) w += (wheel[k]+bar)*kt[k]/(wheel[k]+bar+kt[k]);          // springs and bar share the load, in series with the tyres
        roll[a] = power(half[a], 2)*w;
    }
    o.set("roll_stiffness", {roll[0]*PI/180, roll[1]*PI/180}); o.set("roll_share", roll[0]/std::max(1e-9, roll[0]+roll[1])); o.set("track", {2*half[0], 2*half[1]}); o.set("tyre_rate", {kt[0], kt[1], kt[2], kt[3]});          // N m per degree
    return o;
}
double support(const std::vector<Fastener>& l, const std::vector<std::vector<Push>>& cases) {
    const size_t n = l.size(), K = 6*n; if (!n) return HUGE_VAL;
    constexpr double size = .1; Vec o{}; for (const Fastener& f : l) o = o+f.at; o = o/double(n);
    std::array<std::vector<double>, 6> A; for (auto& row : A) row.assign(K, 0.);          // six loads from three forces and three moments of every fastener, each as a share of its strength
    for (size_t i = 0; i < n; i++) {
        const auto [x, y, z] = l[i].at-o; const double s = l[i].strength, t = s/size; for (size_t c = 0; c < 3; c++) { A[c][3*i+c] = s; A[3+c][3*(n+i)+c] = s*l[i].arm/size; }
        A[3][3*i+1] = -z*t; A[3][3*i+2] = y*t; A[4][3*i] = z*t; A[4][3*i+2] = -x*t; A[5][3*i] = -y*t; A[5][3*i+1] = x*t;
    }
    // The shortest answer, through the singular values of A: its rows are turned until they stand at right angles to each other (one-sided Jacobi).
    std::array<std::vector<double>, 6> B = A; std::array<Six, 6> U{}; for (size_t i = 0; i < 6; i++) U[i][i] = 1.;
    const auto dots = [K](const std::vector<double>& a, const std::vector<double>& b) { double x = 0.; for (size_t j = 0; j < K; j++) x += a[j]*b[j]; return x; };
    for (int round = 0; round < 60; round++) {
        bool moved = false;
        for (size_t p = 0; p < 6; p++) for (size_t q = p+1; q < 6; q++) {
            const double a = dots(B[p], B[p]), b = dots(B[q], B[q]), c = dots(B[p], B[q]); if (std::fabs(c) <= 1e-15*std::sqrt(a*b) || c == 0.) continue;
            moved = true; const double z = (b-a)/(2*c), t = (z < 0 ? -1. : 1.)/(std::fabs(z)+std::sqrt(1+z*z)), cs = 1/std::sqrt(1+t*t), sn = cs*t;
            for (size_t j = 0; j < K; j++) { const double u = B[p][j], v = B[q][j]; B[p][j] = cs*u-sn*v; B[q][j] = sn*u+cs*v; }
            for (size_t j = 0; j < 6; j++) { const double u = U[p][j], v = U[q][j]; U[p][j] = cs*u-sn*v; U[q][j] = sn*u+cs*v; }
        }
        if (!moved) break;
    }
    double value[6], most = 0., worst = 0.; for (size_t i = 0; i < 6; i++) most = std::max(most, value[i] = std::sqrt(dots(B[i], B[i])));
    double load_most = 0., miss = 0.; std::vector<double> share(n, 0.); std::vector<Six> loads;
    for (const auto& c : cases) {
        Six w{}; for (const Push& p : c) { const auto& [fx, fy, fz] = p.force; const auto [x, y, z] = p.at-o; const double v[6] = {fx, fy, fz, (y*fz-z*fy)/size, (z*fx-x*fz)/size, (x*fy-y*fx)/size}; for (size_t i = 0; i < 6; i++) w[i] += v[i]; }
        for (const double x : w) load_most = std::max(load_most, std::fabs(x));
        loads.push_back(w);
    }
    for (const Six& w : loads) {
        std::vector<double> q(K, 0.);
        for (size_t i = 0; i < 6; i++) if (value[i] > 1e-9*most) { double a = 0.; for (size_t j = 0; j < 6; j++) a += U[i][j]*w[j]; a /= value[i]*value[i]; for (size_t j = 0; j < K; j++) q[j] += a*B[i][j]; }
        for (size_t i = 0; i < 6; i++) miss = std::max(miss, std::fabs(dots(A[i], q)-w[i]));
        double here = 0.; for (size_t i = 0; i < n; i++) here = std::max(here, std::sqrt(q[3*i]*q[3*i]+q[3*i+1]*q[3*i+1]+q[3*i+2]*q[3*i+2])+std::sqrt(q[3*(n+i)]*q[3*(n+i)]+q[3*(n+i)+1]*q[3*(n+i)+1]+q[3*(n+i)+2]*q[3*(n+i)+2]));
        worst = std::max(worst, here);
    }
    return miss > 1e-3*load_most ? HUGE_VAL : worst;
}
}
