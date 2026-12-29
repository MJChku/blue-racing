#include "value.hpp"
namespace game::book {
V::operator bool() const {
    switch (x.index()) { case 0: return false; case 1: return std::get<1>(x); case 2: return i() != 0; case 3: return std::get<3>(x) != 0.; case 4: return !s().empty(); case 5: return !r().empty(); default: return !f().fields.empty(); }
}
static size_t place(const V& key, size_t n) { int64_t i = key.i(); if (i < 0) i += int64_t(n); if (i < 0 || size_t(i) >= n) throw std::out_of_range("no such place in a row"); return size_t(i); }
V& V::operator[](const V& key) const {
    if (row()) return r()[place(key, r().size())];
    if (text()) { static thread_local V one[8]; static thread_local int k; k = (k+1)%8; return one[k] = std::string(1, s()[place(key, s().size())]); }
    if (V* v = f().find(key)) return *v;
    throw std::invalid_argument("missing: "+book::text(key));
}
V& V::set(const V& key, V v) const { return (row() ? (*this)[key] : f().add(key)) = std::move(v); }
V V::get(const V& key, V other) const { const V* v = f().find(key); return v ? *v : other; }
V V::setdefault(const V& key, V other) const { if (const V* v = f().find(key)) return *v; return f().add(key) = std::move(other); }
V V::pop(const V& key, V other) const { V* p = f().find(key); if (!p) return other; V v = *p; f().erase(key); return v; }
V V::items() const { Row o; for (const auto& [k, v] : f().fields) o.push_back(L(k, v)); return o; }
V V::values() const { Row o; for (const auto& [k, v] : f().fields) o.push_back(v); return o; }
static char low(char c) { return c >= 'A' && c <= 'Z' ? char(c+32) : c; }
static char high(char c) { return c >= 'a' && c <= 'z' ? char(c-32) : c; }
V V::lower() const { std::string t = s(); for (char& c : t) c = low(c); return t; }
V V::upper() const { std::string t = s(); for (char& c : t) c = high(c); return t; }
V V::capitalize() const { std::string t = lower().s(); if (!t.empty()) t[0] = high(t[0]); return t; }
V V::split(const V& by) const { Row o; const std::string& t = s(); size_t a = 0; for (size_t b; (b = t.find(by.s(), a)) != t.npos; a = b+by.s().size()) o.push_back(t.substr(a, b-a)); o.push_back(t.substr(a)); return o; }
V V::partition(const V& by) const { const std::string& t = s(); const size_t a = t.find(by.s()); return a == t.npos ? L(t, "", "") : L(t.substr(0, a), by, t.substr(a+by.s().size())); }
V V::replace(const V& a, const V& b) const { std::string t = s(); for (size_t i = 0; (i = t.find(a.s(), i)) != t.npos; i += b.s().size()) t.replace(i, a.s().size(), b.s()); return t; }
V V::startswith(const V& a) const { if (a.row()) { for (const V& v : a.r()) if (startswith(v)) return true; return false; } return s().compare(0, a.s().size(), a.s()) == 0; }
V V::endswith(const V& a) const { const std::string &t = s(), &e = a.s(); return t.size() >= e.size() && t.compare(t.size()-e.size(), e.size(), e) == 0; }
Json V::json() const {
    switch (x.index()) {
        case 0: return {}; case 1: return std::get<1>(x); case 2: return i(); case 3: return std::get<3>(x); case 4: return s();
        case 5: { Json j = Json::list(); for (const V& v : r()) j.push(v.json()); return j; }
        default: { Json j = Json::object(); for (const auto& [k, v] : f().fields) j.fields_().emplace_back(book::text(k), v.json()); return j; }
    }
}
Row iter(const V& l) { if (l.row()) return l.r(); Row o; if (l.text()) for (const char c : l.s()) o.push_back(std::string(1, c)); else for (const auto& [k, v] : l.f().fields) o.push_back(k); return o; }

V operator+(const V& a, const V& b) {
    if (a.text()) return a.s()+b.s();
    if (a.row()) { Row o = a.r(); const Row p = b.r(); o.insert(o.end(), p.begin(), p.end()); return o; }
    return a.whole() && b.whole() ? V(a.i()+b.i()) : V(a.d()+b.d());
}
V operator-(const V& a, const V& b) {
    if (a.row()) { Row o; for (size_t i = 0; i < a.r().size(); i++) o.push_back(a.r()[i]-b[i]); return o; }        // of two rows: place by place
    return a.whole() && b.whole() ? V(a.i()-b.i()) : V(a.d()-b.d());
}
V operator*(const V& a, const V& b) {
    if (a.number() && b.number()) return a.whole() && b.whole() ? V(a.i()*b.i()) : V(a.d()*b.d());
    if (a.number()) return b*a;
    V o = a.text() ? V("") : L(); for (int64_t n = b.i(); n > 0; n--) o = o+a; return o;
}
V operator/(const V& a, const V& b) { if (b.d() == 0.) throw std::invalid_argument("division by zero"); return a.d()/b.d(); }
V operator-(const V& a) { return a.whole() ? V(-a.i()) : V(-a.d()); }
bool operator==(const V& a, const V& b) {
    if (a.number() && b.number()) return a.d() == b.d();
    if (a.text() && b.text()) return a.s() == b.s();
    if (a.row() && b.row()) { if (a.r().size() != b.r().size()) return false; for (size_t i = 0; i < a.r().size(); i++) if (!(a.r()[i] == b.r()[i])) return false; return true; }
    if (a.record() && b.record()) { if (a.f().fields.size() != b.f().fields.size()) return false; for (const auto& [k, v] : a.f().fields) { const V* w = b.f().find(k); if (!w || !(v == *w)) return false; } return true; }
    return a.none() && b.none();
}
bool operator<(const V& a, const V& b) {
    if (a.text()) return a.s() < b.s();
    if (a.row()) { for (size_t i = 0; i < a.r().size() && i < b.r().size(); i++) if (!(a.r()[i] == b.r()[i])) return a.r()[i] < b.r()[i]; return a.r().size() < b.r().size(); }
    return a.d() < b.d();
}
V floordiv(const V& a, const V& b) { if (!a.whole() || !b.whole()) return game::floordiv(a.d(), b.d()); const int64_t x = a.i(), y = b.i(), q = x/y; return q-(x%y != 0 && (x < 0) != (y < 0)); }
V mod(const V& a, const V& b) { if (!a.whole() || !b.whole()) return game::mod(a.d(), b.d()); const int64_t y = b.i(), r = a.i()%y; return r != 0 && (r < 0) != (y < 0) ? r+y : r; }
V to_the(const V& a, const V& b) {
    if (a.whole() && b.whole() && b.i() >= 0) { int64_t o = 1; for (int64_t n = b.i(); n > 0; n--) o *= a.i(); return o; }
    return game::power(a.d(), b.d());
}
bool in(const V& a, const V& l) {
    if (l.record()) return l.f().find(a);
    if (l.text()) return l.s().find(a.s()) != std::string::npos;
    for (const V& v : l.r()) if (v == a) return true;
    return false;
}
V slice(const V& l, const V& from, const V& to) {
    const int64_t n = l.text() ? int64_t(l.s().size()) : int64_t(l.r().size()); const auto end = [&](const V& v, int64_t other) { if (v.none()) return other; const int64_t i = v.i(); return std::min(n, std::max<int64_t>(0, i < 0 ? i+n : i)); };
    const int64_t a = end(from, 0), b = std::max(a, end(to, n)); if (l.text()) return l.s().substr(size_t(a), size_t(b-a));
    return Row(l.r().begin()+a, l.r().begin()+b);
}
std::string text(const V& v) { if (v.text()) return v.s(); if (v.none()) return "None"; if (v.boolean()) return v ? "True" : "False"; if (v.whole()) return std::to_string(v.i()); if (v.number()) return repr(v.d()); V::wrong("something to write"); }
std::string text(const V& v, int places) { char b[64]; std::snprintf(b, sizeof b, "%.*f", places, v.d()); return b; }
V len(const V& l) { return l.text() ? l.s().size() : l.row() ? l.r().size() : l.f().fields.size(); }
V range(const V& a, const V& b, const V& step) { Row o; const int64_t d = step.i(); for (int64_t i = b.none() ? 0 : a.i(), n = b.none() ? a.i() : b.i(); d > 0 ? i < n : i > n; i += d) o.push_back(i); return o; }
V enumerate(const V& l, const V& from) { Row o; int64_t i = from.i(); for (const V& v : iter(l)) o.push_back(L(i++, v)); return o; }
V sorted(const V& l) { Row o = iter(l); std::stable_sort(o.begin(), o.end()); return o; }
V unique(const V& l) { Record seen; Row o; for (const V& v : iter(l)) if (v.text() ? !seen.find(v) : !in(v, o)) { if (v.text()) seen.add(v); o.push_back(v); } return o; }
V copy(const V& l) { return iter(l); }
V zip_(std::initializer_list<V> l) { std::vector<Row> in; size_t n = SIZE_MAX; for (const V& v : l) { in.push_back(iter(v)); n = std::min(n, in.back().size()); } Row o; for (size_t i = 0; i < n; i++) { Row r; for (const Row& p : in) r.push_back(p[i]); o.push_back(r); } return o; }
V sum(const V& l, const V& from) {                                     // whole numbers first, then the sum of num.hpp, to which later whole numbers are added plainly
    const Row in = iter(l); size_t i = 0; if (!from.number()) { V o = from; for (const V& v : in) o = o+v; return o; }
    if (from.whole()) { int64_t n = from.i(); while (i < in.size() && in[i].whole()) n += in[i++].i(); if (i == in.size()) return n; }
    Sum s; if (from.whole()) { int64_t n = from.i(); for (size_t k = 0; k < i; k++) n += in[k].i(); s.start(double(n)+in[i++].d()); } else s.start(from.d());
    for (; i < in.size(); i++) if (in[i].whole()) s.plain(in[i].d()); else s.add(in[i].d());
    return s.value();
}
V least(const V& l) { const Row in = iter(l); V o = first(in); for (const V& v : in) if (v < o) o = v; return o; }
V most(const V& l) { const Row in = iter(l); V o = first(in); for (const V& v : in) if (o < v) o = v; return o; }
V min(const V& a, const V& b) { return b < a ? b : a; }
V max(const V& a, const V& b) { return a < b ? b : a; }
V abs(const V& a) { return a.whole() ? V(std::abs(a.i())) : V(std::fabs(a.d())); }
V round(const V& a) { return a.whole() ? V(a.i()) : V(int64_t(game::round(a.d()))); }
V round(const V& a, int places) { return a.whole() ? V(a.i()) : V(game::round(a.d(), places)); }
V real(const V& a) { return a.text() ? std::strtod(a.s().c_str(), nullptr) : a.d(); }
V whole(const V& a) { return a.text() ? V(int64_t(std::stoll(a.s()))) : a.whole() ? V(a.i()) : V(int64_t(a.d())); }
V dist(const V& a, const V& b) { double d[8]; const size_t n = a.r().size(); if (n > 8 || b.r().size() != n) V::wrong("two places"); for (size_t i = 0; i < n; i++) d[i] = a.r()[i].d()-b.r()[i].d(); return detail::norm(d, int(n)); }
V times(const V& v, const V& m) { Row o; for (size_t j = 0; j < m[0].r().size(); j++) { double s = 0.; for (size_t i = 0; i < v.r().size(); i++) s += v.r()[i].d()*m[i][j].d(); o.push_back(s); } return o; }
}
