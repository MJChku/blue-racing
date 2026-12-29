#include "paint.hpp"
#include "../base/num.hpp"
#include <map>
#include <vector>

namespace game::car::paint {
namespace {
// Dry films, thickness m times density kg/m3 (film builds from refinishing data sheets; densities of dry primer about 1500, base coat
// 1300, clear coat 1150 and cast vinyl with its glue 1350). Bare panels need the surfacer to hide the weave.
constexpr double SURFACER = 100e-6*1500, CLEAR = 60e-6*1150, VINYL = 80e-6*1350;
struct Finish { const char *id, *name, *note; double layer; };
constexpr Finish FINISHES[] = {
    {"gloss", "Gloss", "One solid colour under clear coat", SURFACER+35e-6*1300+CLEAR},
    {"metallic", "Metallic", "Metal flakes in the base coat. The car is delivered with it", SURFACER+20e-6*1300+CLEAR},
    {"pearl", "Pearl", "A mid-coat that shifts the colour towards the second one at a flat angle", SURFACER+45e-6*1300+CLEAR},
    {"satin", "Satin", "Silk clear coat", SURFACER+20e-6*1300+45e-6*1150},
    {"matt", "Matt", "No shine at all", SURFACER+20e-6*1300+40e-6*1150},
    {"vinyl", "Vinyl wrap", "Coloured film on lacquered panels, lighter than paint", 30e-6*1150+VINYL},
    {"carbon", "Bare carbon", "Clear lacquer only. The base colour is left off", CLEAR}};
// Share of the painted area that a second layer covers, and the layer's kg/m2.
struct Pattern { const char *id, *name, *note; double share, film; };
constexpr Pattern PATTERNS[] = {
    {"plain", "Plain", "One colour", 0., 0.}, {"stripes", "Twin stripes", "Two stripes over the middle, nose to tail", .12, VINYL}, {"offset", "Single stripe", "One wide stripe left of the middle", .09, VINYL},
    {"split", "Two halves", "The second colour behind a slanted edge in the doors", .45, 20e-6*1300}, {"fade", "Fade", "From the first colour at the nose to the second at the tail", .60, 20e-6*1300}, {"flash", "Side flash", "A wedge along the flanks", .10, VINYL}};
// Painted area of each part, m2, measured on the car model (tools/measure_shells.mjs).
constexpr std::pair<const char*, double> AREA[] = {{"front_clam", 2.62}, {"rear_clam", 2.77}, {"door.l", .93}, {"door.r", .93}, {"tub", .76}, {"mirror.l", .03}, {"mirror.r", .03}};
constexpr std::pair<const char*, double> SIGNS[] = {{"number", .15}, {"name", .14}};          // m2 of vinyl on both sides, and for the name on the tail as well
constexpr size_t LONGEST = 16;
const char* const LETTERS = "letters A to Z, digits, spaces and - . & ' ! +";
template<class L, class N> std::string words(const L& l, N name) { std::string s; const size_t n = std::size(l); for (size_t i = 0; i < n; i++) s += std::string(i == 0 ? "" : i+1 == n ? " or " : ", ")+name(l[i]); return s; }
template<class L> const auto* find(const L& l, const std::string& id) { for (const auto& x : l) if (x.id == id) return &x; return static_cast<decltype(&*std::begin(l))>(nullptr); }
bool letter(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'); }
std::string word(const Json& p, const char* key, const char* other) { const Json& v = p.get(key); return v.is_text() ? v.str() : other; }
double layers(const Json& p) { const Pattern& q = *find(PATTERNS, word(p, "pattern", "plain")); return find(FINISHES, word(p, "finish", "metallic"))->layer+q.share*q.film; }          // kg/m2 of the films on a painted panel
double signs(const Json& p) { Sum s; for (const auto& [k, a] : SIGNS) if (p.find(k)) s.add(VINYL*a); return s.value(); }
}
std::string listed() { return words(KEYS, [](const char* k) { return std::string(k); }); }
Json check(const std::string& key, const Json& v) {
    if (v.null() || (v.is_text() && v.str().empty())) return {};
    if (key == "base" || key == "second" || key == "rims" || key == "calipers") {
        if (v.is_text() && v.str().size() == 7 && v.str()[0] == '#') {
            std::string s = v.str(); bool good = true; for (size_t i = 1; i < 7; i++) { char& c = s[i]; if (c >= 'A' && c <= 'F') c = char(c+32); good &= (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'); } if (good) return s;
        }
        throw std::invalid_argument(key+" must be a colour written as # and six hexadecimal digits, such as #1f5fe0");
    }
    const auto id = [](const auto& x) { return std::string(x.id); };
    if (key == "finish") { if (v.is_text() && find(FINISHES, v.str())) return v; throw std::invalid_argument("finish must be "+words(FINISHES, id)); }
    if (key == "pattern") { if (v.is_text() && find(PATTERNS, v.str())) return v.str() == "plain" ? Json() : v; throw std::invalid_argument("pattern must be "+words(PATTERNS, id)); }
    if (key == "number") {
        if (v.is_text() && v.str().size() <= 3 && v.str().find_first_not_of("0123456789") == std::string::npos) return std::stoi(v.str());
        if (v.is_int() && v.integer() >= 0 && v.integer() <= 999) return v;
        throw std::invalid_argument("number must be a whole number from 0 to 999");
    }
    if (key == "name") {
        std::string s; bool good = v.is_text(), gap = false;
        if (good) for (const char c : v.str()) { if (c == ' ' || (c >= '\t' && c <= '\r')) { gap = !s.empty(); continue; } if (gap) s += ' '; gap = false; s += c; good &= letter(c) || std::string_view(".&'!+-").find(c) != std::string_view::npos; }
        if (v.is_text() && s.empty()) return {};
        if (good && s.size() <= LONGEST && letter(s[0])) return s;
        throw std::invalid_argument("name may have up to "+std::to_string(LONGEST)+" characters and must start with a letter or a digit. Allowed are "+LETTERS);
    }
    throw std::invalid_argument("Paint has no "+key+". You can set "+listed());
}
Json clean(const Json& d) {
    Json out = Json::object(); if (!d.is_object()) return out;
    for (const char* k : KEYS) try { Json v = check(k, d.get(k)); if (!v.null()) out[k] = std::move(v); } catch (const std::invalid_argument&) {}
    return out;
}
double extra(const std::string& i, const Json& p) {
    if (!p.truth()) return 0.;
    for (const auto& [k, a] : AREA) if (i == k) return a*(layers(p)-find(FINISHES, "metallic")->layer)+(i == "door.l" || i == "door.r" ? signs(p)/2 : 0.);
    return 0.;
}
Json options() {
    Json keys = Json::list(), finishes = Json::list(), patterns = Json::list(); for (const char* k : KEYS) keys.push(k);
    for (const Finish& f : FINISHES) { Sum all; for (const auto& x : AREA) all.add(x.second); finishes.push(Json::object({{"id", f.id}, {"name", f.name}, {"note", f.note}, {"mass", round(all.value()*f.layer, 2)}})); }
    for (const Pattern& q : PATTERNS) patterns.push(Json::object({{"id", q.id}, {"name", q.name}, {"note", q.note}}));
    return Json::object({{"keys", keys}, {"longest", LONGEST}, {"letters", LETTERS}, {"finishes", finishes}, {"patterns", patterns}});
}
}
