#include "json.hpp"
#include "num.hpp"

namespace game {
void Json::wrong(const char* what) { throw std::invalid_argument(std::string("expected ")+what); }
bool Json::truth() const {
    switch (what) {
        case Null: return false; case Bool: return n.yes; case Int: return n.whole != 0; case Real: return n.real != 0.;
        case Text: case Raw: return !text.empty(); case List: return !items.empty(); default: return !fields.empty();
    }
}
bool operator==(const Json& a, const Json& b) {
    if (a.is_number() && b.is_number()) return a.is_int() && b.is_int() ? a.integer() == b.integer() : a.number() == b.number();
    if (a.kind() != b.kind()) return false;
    switch (a.kind()) {
        case Json::Null: return true; case Json::Bool: return a.boolean() == b.boolean(); case Json::Text: return a.str() == b.str(); case Json::List: return a.list_() == b.list_();
        case Json::Object: {
            if (a.size() != b.size()) return false;
            for (const auto& f : a.fields_()) { const Json* o = b.find(f.first); if (!o || !(f.second == *o)) return false; }
            return true;
        }
        default: return a.dump() == b.dump();
    }
}
void Json::quote(std::string& out, std::string_view s) {
    static const char hex[] = "0123456789abcdef";
    auto unit = [&](unsigned u) { out += "\\u"; for (int k = 12; k >= 0; k -= 4) out += hex[u>>k&15]; };
    out += '"';
    for (size_t i = 0; i < s.size();) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        if (c < 0x80) {
            i++;
            switch (c) {
                case '"': out += "\\\""; break; case '\\': out += "\\\\"; break; case '\n': out += "\\n"; break; case '\r': out += "\\r"; break;
                case '\t': out += "\\t"; break; case '\b': out += "\\b"; break; case '\f': out += "\\f"; break;
                default: if (c < 0x20 || c == 0x7f) { if (c == 0x7f) out += char(c); else unit(c); } else out += char(c);
            }
            continue;
        }
        const int more = c >= 0xf0 ? 3 : c >= 0xe0 ? 2 : 1; unsigned u = c&(more == 3 ? 7 : more == 2 ? 15 : 31); i++;
        for (int k = 0; k < more && i < s.size(); k++) u = u<<6 | (static_cast<unsigned char>(s[i++])&63);
        if (u >= 0x10000) { u -= 0x10000; unit(0xd800|u>>10); unit(0xdc00|(u&0x3ff)); } else unit(u);
    }
    out += '"';
}
void Json::write(std::string& out, bool spaced) const {
    switch (what) {
        case Null: out += "null"; break; case Bool: out += n.yes ? "true" : "false"; break; case Int: out += std::to_string(n.whole); break;
        case Real: if (std::isfinite(n.real)) game::write(out, n.real); else out += std::isnan(n.real) ? "NaN" : n.real > 0 ? "Infinity" : "-Infinity"; break;
        case Text: quote(out, text); break; case Raw: out += text; break;
        case List: { out += '['; bool first = true; for (const auto& j : items) { if (!first) out += spaced ? ", " : ","; first = false; j.write(out, spaced); } out += ']'; break; }
        case Object: { out += '{'; bool first = true; for (const auto& f : fields) { if (!first) out += spaced ? ", " : ","; first = false; quote(out, f.first); out += spaced ? ": " : ":"; f.second.write(out, spaced); } out += '}'; }
    }
}
namespace {
struct Reader {
    std::string_view s; size_t i = 0;
    [[noreturn]] void bad(const char* why) const { throw std::invalid_argument(std::string("JSON: ")+why+" at "+std::to_string(i)); }
    void blank() { while (i < s.size() && (s[i] == ' ' || s[i] == '\n' || s[i] == '\r' || s[i] == '\t')) i++; }
    bool take(std::string_view w) { if (s.substr(i, w.size()) != w) return false; i += w.size(); return true; }
    unsigned four() {
        if (i+4 > s.size()) bad("short escape");
        unsigned u = 0;
        for (int k = 0; k < 4; k++) { const char c = s[i++]; u = u<<4 | unsigned(c >= '0' && c <= '9' ? c-'0' : c >= 'a' && c <= 'f' ? c-'a'+10 : c >= 'A' && c <= 'F' ? c-'A'+10 : 99); if (u > 0xffff) bad("wrong escape"); }
        return u;
    }
    std::string text() {
        std::string out; i++;
        for (;;) {
            if (i >= s.size()) bad("text without end");
            const char c = s[i++];
            if (c == '"') return out;
            if (static_cast<unsigned char>(c) < 0x20) bad("control character in a text");
            if (c != '\\') { out += c; continue; }
            if (i >= s.size()) bad("text without end");
            const char e = s[i++];
            switch (e) {
                case 'n': out += '\n'; break; case 't': out += '\t'; break; case 'r': out += '\r'; break; case 'b': out += '\b'; break; case 'f': out += '\f'; break;
                case '"': case '\\': case '/': out += e; break;
                case 'u': {
                    unsigned u = four();
                    if (u >= 0xd800 && u < 0xdc00 && take("\\u")) { const unsigned low = four(); if (low < 0xdc00 || low > 0xdfff) bad("half a letter"); u = 0x10000+((u-0xd800)<<10)+(low-0xdc00); }
                    if (u < 0x80) out += char(u);
                    else if (u < 0x800) { out += char(0xc0|u>>6); out += char(0x80|(u&63)); }
                    else if (u < 0x10000) { out += char(0xe0|u>>12); out += char(0x80|(u>>6&63)); out += char(0x80|(u&63)); }
                    else { out += char(0xf0|u>>18); out += char(0x80|(u>>12&63)); out += char(0x80|(u>>6&63)); out += char(0x80|(u&63)); }
                    break;
                }
                default: bad("unknown escape");
            }
        }
    }
    Json number() {
        const size_t a = i; bool real = false; if (i < s.size() && s[i] == '-') i++;
        if (take("Infinity")) return s[a] == '-' ? -HUGE_VAL : HUGE_VAL;
        auto digits = [&] { const size_t b = i; while (i < s.size() && s[i] >= '0' && s[i] <= '9') i++; if (i == b) bad("not a value"); };
        const size_t first = i; digits(); if (s[first] == '0' && i-first > 1) { i = first+1; }
        if (i+1 < s.size() && s[i] == '.' && s[i+1] >= '0' && s[i+1] <= '9') { real = true; i++; digits(); }
        if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) { real = true; i++; if (i < s.size() && (s[i] == '+' || s[i] == '-')) i++; digits(); }
        const std::string t(s.substr(a, i-a));
        if (!real && t.size() < 19) return std::strtoll(t.c_str(), nullptr, 10);
        return std::strtod(t.c_str(), nullptr);
    }
    Json value(int deep) {
        if (deep > 200) bad("nested too deep");
        blank(); if (i >= s.size()) bad("nothing there");
        const char c = s[i];
        if (c == '"') return text();
        if (c == '{') {
            Json o = Json::object(); i++; blank(); if (take("}")) return o;
            for (;;) {
                blank(); if (i >= s.size() || s[i] != '"') bad("no key");
                const std::string key = text(); blank(); if (!take(":")) bad("no colon");
                o[key] = value(deep+1); blank(); if (take("}")) return o; if (!take(",")) bad("no comma");
            }
        }
        if (c == '[') {
            Json l = Json::list(); i++; blank(); if (take("]")) return l;
            for (;;) { l.push(value(deep+1)); blank(); if (take("]")) return l; if (!take(",")) bad("no comma"); }
        }
        if (take("true")) return true;
        if (take("false")) return false;
        if (take("null")) return nullptr;
        if (take("NaN")) return double(NAN);
        if (take("Infinity")) return HUGE_VAL;
        return number();
    }
};
}
Json Json::parse(std::string_view s) { Reader r{s}; Json j = r.value(0); r.blank(); if (r.i != s.size()) r.bad("more after the end"); return j; }
}
