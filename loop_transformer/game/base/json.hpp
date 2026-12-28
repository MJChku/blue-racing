// JSON: a value that keeps the order of its keys and the difference between 1 and 1.0, and a writer straight into text. Numbers look as Python writes them.
#pragma once
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace game {
class Json {
public:
    enum Kind : uint8_t { Null, Bool, Int, Real, Text, List, Object, Raw };        // Raw: finished JSON that is copied as it is
    using Items = std::vector<Json>;
    using Fields = std::vector<std::pair<std::string, Json>>;
private:
    Kind what = Null; union { bool yes; int64_t whole; double real; } n{}; std::string text; Items items; Fields fields;
public:
    Json() = default;
    Json(std::nullptr_t) {}
    Json(bool b) : what(Bool) { n.yes = b; }
    Json(int i) : what(Int) { n.whole = i; }
    Json(long i) : what(Int) { n.whole = i; }
    Json(long long i) : what(Int) { n.whole = i; }
    Json(unsigned long i) : what(Int) { n.whole = int64_t(i); }
    Json(double d) : what(Real) { n.real = d; }
    Json(const char* s) : what(Text), text(s) {}
    Json(std::string s) : what(Text), text(std::move(s)) {}
    Json(std::string_view s) : what(Text), text(s) {}
    Json(Items l) : what(List), items(std::move(l)) {}
    template<class T> Json(const std::vector<T>& l) : what(List) { items.reserve(l.size()); for (const auto& x : l) items.emplace_back(T(x)); }
    static Json list() { Json j; j.what = List; return j; }
    static Json object() { Json j; j.what = Object; return j; }
    static Json raw(std::string s) { Json j; j.what = Raw; j.text = std::move(s); return j; }
    static Json parse(std::string_view);                               // throws std::invalid_argument
    static Json object(std::initializer_list<std::pair<const char*, Json>> l) { Json j = object(); for (auto& f : l) j.fields.emplace_back(f.first, f.second); return j; }

    Kind kind() const { return what; }
    bool null() const { return what == Null; }
    bool is_text() const { return what == Text; }
    bool is_int() const { return what == Int; }                        // not for true and false, which Python counts as whole numbers
    bool is_number() const { return what == Int || what == Real; }
    bool is_object() const { return what == Object; }
    bool is_list() const { return what == List; }
    bool boolean() const { if (what != Bool) wrong("true or false"); return n.yes; }
    int64_t integer() const { if (what != Int) wrong("a whole number"); return n.whole; }
    double number() const { if (what == Int) return double(n.whole); if (what != Real) wrong("a number"); return n.real; }
    const std::string& str() const { if (what != Text) wrong("a text"); return text; }
    bool truth() const;                                                // as Python's bool()
    const Items& list_() const { if (what != List) wrong("a list"); return items; }
    Items& list_() { if (what != List) wrong("a list"); return items; }
    const Fields& fields_() const { if (what != Object) wrong("an object"); return fields; }
    Fields& fields_() { if (what != Object) wrong("an object"); return fields; }
    size_t size() const { return what == Object ? fields.size() : items.size(); }
    const Json& operator[](size_t i) const { return list_().at(i); }
    const Json* find(std::string_view key) const { for (const auto& f : fields) if (f.first == key) return &f.second; return nullptr; }
    const Json& at(std::string_view key) const { if (const Json* j = find(key)) return *j; throw std::invalid_argument("missing: "+std::string(key)); }
    const Json& get(std::string_view key) const { static const Json none; const Json* j = find(key); return j ? *j : none; }
    Json& operator[](std::string_view key) { if (what == Null) what = Object; for (auto& f : fields_()) if (f.first == key) return f.second; fields.emplace_back(std::string(key), Json()); return fields.back().second; }
    void erase(std::string_view key) { for (size_t i = 0; i < fields.size(); i++) if (fields[i].first == key) { fields.erase(fields.begin()+long(i)); return; } }
    void push(Json j) { if (what == Null) what = List; list_().push_back(std::move(j)); }
    std::vector<double> numbers() const { std::vector<double> v; v.reserve(size()); for (const auto& j : list_()) v.push_back(j.number()); return v; }

    // spaced: ", " and ": " as json.dumps does without `separators`; otherwise without blanks. Letters beyond ASCII are written as \u....
    void write(std::string& out, bool spaced = false) const;
    std::string dump(bool spaced = false) const { std::string s; write(s, spaced); return s; }
    static void quote(std::string& out, std::string_view s);
private:
    [[noreturn]] static void wrong(const char* what);
};
bool operator==(const Json&, const Json&);
inline bool operator!=(const Json& a, const Json& b) { return !(a == b); }
}
