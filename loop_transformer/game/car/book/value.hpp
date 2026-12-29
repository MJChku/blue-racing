// A value as the catalogue is written with: a number, a text, a row or a record with named fields, by the same rules as in Python, where the catalogue was written first.
// Rows and records are shared: a copy of a V is the same row. For building the book at the start only; the laws read plain numbers.
#pragma once
#include "../../base/json.hpp"
#include "../../base/num.hpp"
#include <functional>
#include <memory>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <unordered_map>
#include <variant>
#include <vector>

namespace game::book {
class V; struct Arg; class Args;
using Row = std::vector<V>;
struct Record;
class V {
    std::variant<std::monostate, bool, int64_t, double, std::string, std::shared_ptr<Row>, std::shared_ptr<Record>, std::shared_ptr<std::function<V(Args)>>> x;
public:
    V() = default;
    V(bool b) : x(b) {}
    V(int i) : x(int64_t(i)) {}
    V(int64_t i) : x(i) {}
    V(size_t i) : x(int64_t(i)) {}
    V(double d) : x(d) {}
    V(const char* s) : x(std::string(s)) {}
    V(std::string s) : x(std::move(s)) {}
    V(Row r) : x(std::make_shared<Row>(std::move(r))) {}
    V(Record r);
    V(std::function<V(Args)> f);
    template<class T> V(const T*) = delete;

    bool none() const { return x.index() == 0; }
    bool boolean() const { return x.index() == 1; }
    bool whole() const { return x.index() == 1 || x.index() == 2; }
    bool number() const { return x.index() >= 1 && x.index() <= 3; }
    bool text() const { return x.index() == 4; }
    bool row() const { return x.index() == 5; }
    bool record() const { return x.index() == 6; }
    int64_t i() const { return x.index() == 1 ? int64_t(std::get<1>(x)) : x.index() == 2 ? std::get<2>(x) : (wrong("a whole number"), 0); }
    double d() const { return x.index() == 3 ? std::get<3>(x) : whole() ? double(i()) : (wrong("a number"), 0.); }
    const std::string& s() const { if (!text()) wrong("a text"); return std::get<4>(x); }
    Row& r() const { if (!row()) wrong("a row"); return *std::get<5>(x); }
    Record& f() const { if (!record()) wrong("a record"); return *std::get<6>(x); }
    explicit operator bool() const;
    V& operator[](const V& key) const;                                 // throws if there is no such place or field
    V& set(const V& key, V v) const;

    template<class... T> V operator()(T&&... t) const;                 // of a function in a row
    void append(V v) const { r().push_back(std::move(v)); }
    V get(const V& key, V other = V()) const;
    V setdefault(const V& key, V other) const;
    V pop(const V& key, V other) const;
    void update(std::initializer_list<Arg>) const;
    template<class... T> void update(T&&... t) const { update({Arg(std::forward<T>(t))...}); }
    V items() const; V values() const;
    V capitalize() const; V lower() const; V upper() const;
    V split(const V& by) const; V partition(const V& by) const; V replace(const V& a, const V& b) const;
    V startswith(const V&) const; V endswith(const V&) const;
    Json json() const;
    [[noreturn]] static void wrong(const char* what) { throw std::invalid_argument(std::string("the book expects ")+what); }
};
struct Record {
    std::vector<std::pair<V, V>> fields; std::unordered_map<std::string, size_t> places;       // texts as keys are found by their place
    V* find(const V& key) {
        if (key.text()) { const auto p = places.find(key.s()); return p == places.end() ? nullptr : &fields[p->second].second; }
        for (auto& f : fields) if (!f.first.text() && key.number() && f.first.d() == key.d()) return &f.second;
        return nullptr;
    }
    V& add(const V& key) { if (V* v = find(key)) return *v; if (key.text()) places[key.s()] = fields.size(); fields.emplace_back(key, V()); return fields.back().second; }
    void erase(const V& key) { V* v = find(key); if (!v) return; size_t i = 0; while (&fields[i].second != v) i++; fields.erase(fields.begin()+long(i)); places.clear(); for (i = 0; i < fields.size(); i++) if (fields[i].first.text()) places[fields[i].first.s()] = i; }
};
inline V::V(Record r) : x(std::make_shared<Record>(std::move(r))) {}

// ---------- what a call or a row takes: values, values with a name, and whole rows or records spread out ----------
struct Name { const char* name; template<class T> Arg operator=(T&& v) const; };
inline Name operator""_k(const char* s, size_t) { return {s}; }        // "radius"_k = .02
struct Arg {
    enum Is { One, Named, All, Rest } is = One; V name, value;
    template<class T, class = std::enable_if_t<std::is_constructible_v<V, T&&> && !std::is_same_v<std::decay_t<T>, Arg>>> Arg(T&& v) : value(std::forward<T>(v)) {}
    Arg(Is what, V n, V v) : is(what), name(std::move(n)), value(std::move(v)) {}
};
template<class T> Arg Name::operator=(T&& v) const { return Arg(Arg::Named, name, V(std::forward<T>(v))); }
inline Arg field(V name, V v) { return Arg(Arg::Named, std::move(name), std::move(v)); }        // a field whose name is worked out
inline Arg all(V row) { return Arg(Arg::All, V(), std::move(row)); }
inline Arg rest(V record) { return Arg(Arg::Rest, V(), std::move(record)); }
Row iter(const V&);                                                    // what a loop over it meets

inline V row(std::initializer_list<Arg> l) { Row r; for (const Arg& a : l) if (a.is == Arg::All) for (V& v : iter(a.value)) r.push_back(std::move(v)); else r.push_back(a.value); return r; }
inline V record(std::initializer_list<Arg> l) { Record r; for (const Arg& a : l) if (a.is == Arg::Rest || a.is == Arg::One) for (const auto& [k, v] : a.value.f().fields) r.add(k) = v; else r.add(a.name) = a.value; return r; }
template<class... T> V L(T&&... t) { return row({Arg(std::forward<T>(t))...}); }       // a row
template<class... T> V D(T&&... t) { return record({Arg(std::forward<T>(t))...}); }    // a record
inline V L() { return Row(); }
inline V D() { return Record(); }
inline void V::update(std::initializer_list<Arg> l) const { const V more = book::record(l); for (const auto& [k, v] : more.f().fields) f().add(k) = v; }

// The arguments of a function that is called with names. Each a("x") takes the next one, or the one named so.
class Args {
    Row in; Record named; size_t next = 0;
public:
    Args(std::initializer_list<Arg> l) {
        for (const Arg& a : l) switch (a.is) {
            case Arg::One: in.push_back(a.value); break;
            case Arg::Named: named.add(a.name) = a.value; break;
            case Arg::All: for (V& v : iter(a.value)) in.push_back(std::move(v)); break;
            case Arg::Rest: for (const auto& [k, v] : a.value.f().fields) named.add(k) = v; break;
        }
    }
    V operator()(const char* name) { if (next < in.size()) return in[next++]; V v = only(name, V("\x01")); if (v.text() && v.s() == "\x01") throw std::invalid_argument(std::string("missing: ")+name); return v; }
    V operator()(const char* name, V other) { return next < in.size() ? in[next++] : only(name, std::move(other)); }
    V only(const char* name, V other) { V* p = named.find(name); if (!p) return other; V v = *p; named.erase(name); return v; }        // never by its place
    V row() { Row r(in.begin()+long(next), in.end()); next = in.size(); return r; }
    V rest() { Record r = std::move(named); named = {}; return r; }
    void done() const { if (next < in.size()) throw std::invalid_argument("too many arguments"); if (!named.fields.empty()) throw std::invalid_argument("no such argument: "+named.fields[0].first.s()); }
};
class Fn {                                                             // a function that is called with names, or handed to another one
    std::function<V(Args)> f;
public:
    Fn(std::function<V(Args)> g) : f(std::move(g)) {}
    template<class... T> V operator()(T&&... t) const { return f(Args{Arg(std::forward<T>(t))...}); }
    operator V() const { return V(f); }
};
inline V::V(std::function<V(Args)> f) : x(std::make_shared<std::function<V(Args)>>(std::move(f))) {}
template<class... T> V V::operator()(T&&... t) const { if (x.index() != 7) wrong("a function"); return (*std::get<7>(x))(Args{Arg(std::forward<T>(t))...}); }

// ---------- the rules of Python ----------
V operator+(const V&, const V&); V operator-(const V&, const V&); V operator*(const V&, const V&); V operator/(const V&, const V&); V operator-(const V&);
bool operator==(const V&, const V&); bool operator<(const V&, const V&);
inline bool operator!=(const V& a, const V& b) { return !(a == b); }
inline bool operator>(const V& a, const V& b) { return b < a; }
inline bool operator<=(const V& a, const V& b) { return a < b || a == b; }
inline bool operator>=(const V& a, const V& b) { return b < a || a == b; }
V floordiv(const V&, const V&); V mod(const V&, const V&); V to_the(const V&, const V&);
bool in(const V&, const V&);
V slice(const V&, const V& from, const V& to = V());
std::string text(const V&); std::string text(const V&, int places);    // as in "{x}" and "{x:.1f}"
inline V join_(std::initializer_list<V> l) { std::string s; for (const V& v : l) s += text(v); return s; }
template<class... T> V F(T&&... t) { return join_({V(std::forward<T>(t))...}); }       // the pieces of a text one after the other
inline V fixed(const V& v, int places) { return text(v, places); }
V len(const V&); V range(const V& a, const V& b = V(), const V& step = 1); V enumerate(const V&, const V& from = 0); V sorted(const V&); V unique(const V&); V copy(const V&);
V zip_(std::initializer_list<V>); template<class... T> V zip(T&&... t) { return zip_({V(std::forward<T>(t))...}); }
V sum(const V&, const V& from = 0); V least(const V&); V most(const V&);
V min(const V&, const V&); V max(const V&, const V&); V abs(const V&);
V round(const V&); V round(const V&, int places); V real(const V&); V whole(const V&);
inline V sqrt(const V& x) { return std::sqrt(x.d()); }
inline V sin(const V& x) { return std::sin(x.d()); }
inline V cos(const V& x) { return std::cos(x.d()); }
inline V asin(const V& x) { return std::asin(x.d()); }
inline V atan2(const V& y, const V& x) { return std::atan2(y.d(), x.d()); }
inline V copysign(const V& x, const V& y) { return std::copysign(x.d(), y.d()); }
inline V radians(const V& x) { return game::radians(x.d()); }
V dist(const V& a, const V& b);
V times(const V& v, const V& m);                                       // a row times a matrix
template<class G> V each(const V& l, G g) {                            // [g(x) for x in l]
    Row out;
    for (const V& x : iter(l)) {
        if constexpr (std::is_invocable_v<G, V>) out.push_back(g(x));
        else if constexpr (std::is_invocable_v<G, V, V>) out.push_back(g(x[0], x[1]));
        else if constexpr (std::is_invocable_v<G, V, V, V>) out.push_back(g(x[0], x[1], x[2]));
        else out.push_back(g(x[0], x[1], x[2], x[3]));
    }
    return out;
}
template<class G> V collect(G g) { V out = L(); g(out); return out; }  // the same with conditions, or over several loops
template<class G> V gather(G g) { V out = D(); g(out); return out; }
inline V first(const V& l) { if (l.r().empty()) throw std::invalid_argument("nothing fits"); return l.r()[0]; }
inline V either(const V& a, const V& b) { return a ? a : b; }
inline V both(const V& a, const V& b) { return a ? b : a; }
}
