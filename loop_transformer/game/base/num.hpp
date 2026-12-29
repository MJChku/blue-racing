// Numbers as CPython 3.12 has them, so that a race goes the same way as before: its sum, hypot, dist, round and repr.
#pragma once
#include <algorithm>
#include <cfloat>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <initializer_list>
#include <string>
#include <vector>

namespace game {
constexpr double PI = 3.141592653589793, TAU = 6.283185307179586;
inline double clip(double v, double a, double b) { return std::min(std::max(v, a), b); }
inline double degrees(double x) { return x*(180./PI); }
inline double radians(double x) { return x*(PI/180.); }

// x**2 of Python goes through pow(), which is not x*x in one case of a thousand. The compiler must not see that it is a square.
inline double power(double x, double n) { static double (*const volatile f)(double, double) = std::pow; return f(x, n); }

// sum() keeps what each addition loses (Neumaier), since Python 3.12.
class Sum {
    double f = 0., c = 0.;
public:
    void add(double x) {
        const double t = f+x;
        c += std::fabs(f) >= std::fabs(x) ? (f-t)+x : (x-t)+f; f = t;
    }
    void start(double x) { f = x; c = 0.; }
    void plain(double x) { f += x; }                                   // a whole number among the others
    double value() const { return c != 0. && std::isfinite(c) ? f+c : f; }
};
template<class It> double sum(It a, It b) { Sum s; for (; a != b; ++a) s.add(double(*a)); return s.value(); }
inline double sum(std::initializer_list<double> l) { return sum(l.begin(), l.end()); }
inline double sum(const std::vector<double>& l) { return sum(l.begin(), l.end()); }

namespace detail {
inline void product(double x, double y, double& hi, double& lo) {      // exact, for the scaled numbers below (Dekker)
    constexpr double split = 134217729.;
    double t = x*split; const double xh = t-(t-x), xl = x-xh; t = y*split; const double yh = t-(t-y), yl = y-yh;
    hi = x*y; lo = ((xh*yh-hi)+xh*yl+xl*yh)+xl*yl;
}
inline double norm(double* v, int n) {
    double most = 0.; bool nan = false;
    for (int i = 0; i < n; i++) { v[i] = std::fabs(v[i]); nan |= std::isnan(v[i]); if (v[i] > most) most = v[i]; }
    if (std::isinf(most)) return most;
    if (nan) return NAN;
    if (most == 0. || n <= 1) return most;
    int e; std::frexp(most, &e);
    if (e < -1023) { for (int i = 0; i < n; i++) v[i] /= DBL_MIN; return DBL_MIN*norm(v, n); }
    const double scale = std::ldexp(1., -e); double csum = 1., f1 = 0., f2 = 0., hi, lo, s;
    for (int i = 0; i < n; i++) { product(v[i]*scale, v[i]*scale, hi, lo); s = csum+hi; f2 += (csum-s)+hi; csum = s; f1 += lo; }
    double h = std::sqrt(csum-1.+(f1+f2));
    product(-h, h, hi, lo); s = csum+hi; f2 += (csum-s)+hi; csum = s; f1 += lo;
    h += (csum-1.+(f1+f2))/(2.*h);
    return h/scale;
}
}
inline double hypot(double x, double y) { double v[2] = {x, y}; return detail::norm(v, 2); }
inline double hypot(double x, double y, double z) { double v[3] = {x, y, z}; return detail::norm(v, 3); }
inline double dist(const double* a, const double* b) { double v[3] = {a[0]-b[0], a[1]-b[1], a[2]-b[2]}; return detail::norm(v, 3); }

inline double power10(int n) {
    static const double p[] = {1e0,1e1,1e2,1e3,1e4,1e5,1e6,1e7,1e8,1e9,1e10,1e11,1e12,1e13,1e14,1e15}; return p[n];
}
// round(x, n) for n from 0 to 15: the decimal number next to the exact value of x, the even one at a tie.
inline double round(double x, int n) {
    if (!std::isfinite(x) || x == 0.) return x;
    const double p = power10(n), y = x*p, a = std::fabs(y);
    if (a < 4503599627370496.) {
        const double r = std::rint(y), off = std::fabs(std::fabs(y-r)-.5);
        if (off > a*4e-16+1e-300) return r == 0. ? std::copysign(0., x) : r/p;      // clearly not between two of them: r and p are exact, so one division rounds right
    } else if (n == 0) return x;
    char b[400]; std::snprintf(b, sizeof b, "%.*f", n, x); return std::strtod(b, nullptr);
}
inline double round(double x) { return std::nearbyint(x); }                // round(x): a whole number, the even one at a tie

// repr(x): the shortest digits that read back as x.
inline void write(std::string& out, double x) {
    if (!std::isfinite(x)) { out += std::isnan(x) ? "nan" : x < 0 ? "-inf" : "inf"; return; }
    if (x == 0.) { out += std::signbit(x) ? "-0.0" : "0.0"; return; }
    char b[40], digits[24]; int e = 0;
    const double a = std::fabs(x);
    if (a < 1e15 && a >= 1e-4) {                            // most numbers here are rounded to a few places: try that first
        for (const int n : {0, 2, 4, 6}) {
            const double p = power10(n), y = a*p;
            if (y >= 1e15) break;                           // two decimals of up to 15 digits never read back as the same number
            const double r = std::rint(y);
            if (r < 1. || r/p != a) continue;
            char d[24]; int m = 0; for (uint64_t u = uint64_t(r); u; u /= 10) d[m++] = char('0'+u%10);
            while (m <= n) d[m++] = '0';
            if (x < 0) out += '-';
            for (int i = m-1; i >= n; i--) out += d[i];
            out += '.'; int low = 0; while (low < n-1 && d[low] == '0') low++;
            if (n == 0) out += '0'; else for (int i = n-1; i >= low; i--) out += d[i];
            return;
        }
    }
    for (int p = a < 1e-290 ? 1 : 15; p <= 17; p++) {       // numbers next to zero hold fewer digits
        std::snprintf(b, sizeof b, "%.*e", p-1, a); if (std::strtod(b, nullptr) == a) break; }
    int n = 0; const char* q = b; for (; *q && *q != 'e'; q++) if (*q != '.') digits[n++] = *q;
    e = std::atoi(q+1); while (n > 1 && digits[n-1] == '0') n--;
    if (x < 0) out += '-';
    if (e < -4 || e >= 16) {
        out += digits[0]; if (n > 1) { out += '.'; out.append(digits+1, n-1); }
        std::snprintf(b, sizeof b, "e%c%02d", e < 0 ? '-' : '+', std::abs(e)); out += b;
    } else if (e < 0) { out += "0."; out.append(-e-1, '0'); out.append(digits, n); }
    else if (n <= e+1) { out.append(digits, n); out.append(e+1-n, '0'); out += ".0"; }
    else { out.append(digits, e+1); out += '.'; out.append(digits+e+1, n-e-1); }
}
inline std::string repr(double x) { std::string s; write(s, x); return s; }

// np.interp for rising places x[0..n).
inline double interp(double at, const double* x, const double* y, int n) {
    if (at <= x[0]) return y[0];
    if (at >= x[n-1]) return y[n-1];
    const int j = int(std::upper_bound(x, x+n, at)-x)-1;
    if (x[j] == at) return y[j];
    const double slope = (y[j+1]-y[j])/(x[j+1]-x[j]); return slope*(at-x[j])+y[j];
}
// x modulo m as Python has it: never negative for a positive m.
inline double mod(double x, double m) { double r = std::fmod(x, m); if (r == 0.) return std::copysign(0., m); if ((r < 0.) != (m < 0.)) r += m; return r; }
inline double floordiv(double x, double m) {
    double r = std::fmod(x, m), d = (x-r)/m; if (r != 0. && (r < 0.) != (m < 0.)) d -= 1.;
    if (d == 0.) return std::copysign(0., x/m);
    double f = std::floor(d); if (d-f > .5) f += 1.; return f;
}
}
