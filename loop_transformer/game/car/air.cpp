#include "air.hpp"
#include "../base/file.hpp"
#include "../base/num.hpp"
#include "book/geometry.hpp"
#include "book/shells.hpp"
#include "frame.hpp"
#include <algorithm>
#include <cmath>
#include <mutex>
extern "C" double engine_hull(const double* corners, int along, int across, const int* region, const int* other, const double* share, int regions, double height, double length, double floor, double half);

namespace game::car::air {
const std::vector<std::vector<const char*>> PARTS = {{}, {"splitter"}, {"canard_lower.l", "canard_upper.l"}, {"canard_lower.r", "canard_upper.r"}, {"vents"}, {"floor"}, {"diffuser"}, {"wing", "wing_post.l", "wing_post.r", "endplate.l", "endplate.r"}, {"gurney"}, {"skirt.l"}, {"skirt.r"},
    {"front_clam", "arch.fl", "arch.fr"}, {"rear_clam", "arch.rl", "arch.rr", "fin"}, {"door.l"}, {"door.r"}, {"mirror.l", "mirror.r"}};
namespace {
enum Kind { Free, Skin, Ground, Duct, Skirt, Cover };
constexpr const char* REGIONS[] = {"tub", "front_clam", "rear_clam", "door.l", "door.r", "window.l", "window.r", "windscreen", "roof", "rear_window"};          // the skin, by the part that shows it
constexpr Vec UP{0, 1, 0}, DOWN{0, -1, 0}, AHEAD{0, 0, 1}, BACK{0, 0, -1};
constexpr double LONG[2] = {-1.70, -1.95};                             // m, where the long tail begins to stretch and where the back wall begins, which moves as a whole
bool glass(const std::string& p) { return p == "windscreen" || p == "rear_window" || p == "window.l" || p == "window.r"; }
bool ends(const std::string& s, const char* e) { const std::string_view x = e; return s.size() >= x.size() && s.compare(s.size()-x.size(), x.size(), x) == 0; }
double holder(const std::string& p) {                                  // the surface under which a part is reported
    for (size_t n = 0; n < PARTS.size(); n++) for (const char* i : PARTS[n]) if (p == i) return double(n);
    return p == "rear_window" ? 12 : p == "window.l" ? 13 : p == "window.r" ? 14 : 0;
}
double row(const std::string& p) { return p.empty() ? 0. : tables().part.at(p)+1; }          // the row of a part in the tables of holding.hpp, plus one
struct Look { double thick = .004, camber = 0., rough = 0., round = 1., tips = 0., flap = 0.; std::string flap_part = {}; double extra = 0., share = 1., open = 0.; };
Piece piece(Kind k, const std::string& p, const Vec& at, const Vec& out, const Vec& ahead, double span, double chord, const Look& l = {}) {
    return {double(k), holder(p), at[0], at[1], at[2], out[0], out[1], out[2], ahead[0], ahead[1], ahead[2], span, chord, l.thick, l.camber, l.rough, l.round, l.tips, l.flap, row(l.flap_part), l.extra, l.share, l.open, row(p)};
}
// Something that stands in the stream with its broad side. round: its load over that of a sharp plate.
Piece bluff(const std::string& p, const Vec& at, double area, double round, double wide = .3, double share = 1.) { Look l; l.round = round; l.share = share; return piece(Free, p, at, AHEAD, UP, wide, area/wide, l); }
Piece duct(const std::string& p, const Vec& at, const Vec& out, double area, double loss, int core = 0) {          // core: 1 radiator, 2 oil cooler, 3 intercoolers
    Look l; l.extra = loss; Piece x = piece(Duct, p, at, out, out != AHEAD ? AHEAD : UP, area/.1, .1, l); x[19] = core; return x;
}
}
double shape(bool longtail) {
    static std::mutex lock; static double known[2] = {}; std::lock_guard g(lock); double& id = known[longtail]; if (id > 0) return id;
    const Json grid = Json::parse(must_read(folders().game/"parts/skin.json")); const Shape& b = body(); const auto &corners = grid.at("corners").list_(), &cells = grid.at("part").list_(), &shares = grid.at("share").list_(); const int along = int(cells.size()), across = int(cells[0].size());
    std::vector<double> P, share; std::vector<int> sides[2]; double end = b.tail; const V& T = book::shells::TAIL; const double stretch = T["length"].d(), half = T["width"].d()/2, taper = std::tan(T["taper"].d());
    for (const Json& line : corners) for (const Json& c : line.list_()) { double x = c[0].number(), z = c[2].number(); if (longtail) { const double t = stretch*clip((LONG[0]-z)/(LONG[0]-LONG[1]), 0., 1.); x *= 1-t*taper/half; z -= t; } P.insert(P.end(), {x, c[1].number(), z}); }
    if (longtail) end -= stretch;
    for (int s = 0; s < 2; s++) {                                      // to which region each cell belongs, on the left and on the right
        std::vector<int> number; for (const Json& p : grid.at("parts").list_()) for (const std::string& n : {p.str(), p.str()+(s ? ".r" : ".l")}) if (const auto f = std::find(std::begin(REGIONS), std::end(REGIONS), n); f != std::end(REGIONS)) { number.push_back(int(f-std::begin(REGIONS))); break; }
        for (const Json& line : cells) for (const Json& c : line.list_()) for (const Json& x : c.list_()) sides[s].push_back(x.integer() < 0 ? -1 : number.at(size_t(x.integer())));
    }
    for (const Json& line : shares) for (const Json& c : line.list_()) for (const Json& x : c.list_()) share.push_back(x.number());
    id = engine_hull(P.data(), along, across, sides[0].data(), sides[1].data(), share.data(), int(std::size(REGIONS)), b.roof, b.nose-end, b.floor, .82); if (id <= 0) throw std::invalid_argument("not a shape for the air");
    return id;
}
std::vector<Piece> pieces(const Assembly& a, const std::array<double, 4>& tyres) {
    const auto on = [&](const std::string& p) { return a.has(p); }; const auto hurt = [&](const std::string& p) { return a.hurt(p); }; const auto whole = [&](const std::string& p) { return 1-a.hurt(p); }; const auto v = [&](const std::string& k) { return a.knob(k); };
    const auto q = [&](const std::string& p, const char* n, double off = 0.) { return a.has(p) ? a.now(p).get(n, off) : off; }; std::vector<Piece> out; struct Side { std::string s; double g; }; const Side SIDES[] = {{"l", 1.}, {"r", -1.}}; const Shape& b = body();
    // ---------- skin ----------
    const double trim = .3*(1-a.firm("trim")), shell = .5*(1-a.firm("shell"));
    for (size_t i = 0; i < std::size(REGIONS); i++) {                  // the engine knows where a region lies and how large it is
        const std::string p = REGIONS[i]; Look l; l.rough = std::min(1., (glass(p) || p == "tub" ? 0. : hurt(p))+(p == "front_clam" || p == "rear_clam" ? trim : shell)); l.extra = double(i); l.open = p == "tub" ? 0. : !on(p) ? 1. : glass(p) ? hurt(p) : 0.; out.push_back(piece(Skin, p, {}, UP, AHEAD, 1., 1., l));
    }
    for (const auto& [p, z] : std::initializer_list<std::pair<std::string, double>>{{"front_clam", .90}, {"rear_clam", -.55}, {"door.l", -.7}, {"door.r", -.7}})          // the steps along the shut lines of a softer shell
        if (const double step = q(p, "step"); step != 0.) { Look l; l.round = .36; out.push_back(piece(Free, p, {ends(p, ".l") ? .8 : ends(p, ".r") ? -.8 : 0., .6, z}, AHEAD, UP, step/.002, .002, l)); }
    // ---------- under the car: from the lip to the end of the diffuser ----------
    // Nose and lip are curved; both count with the mean over their width, which is where the flat facet of the nose stands.
    constexpr double nose = 2.08, rear = 1.74; double lip = std::max(0., .03+.01*(v("splitter_reach")-2)+q("splitter", "reach")); lip *= on("splitter");
    { Look l; l.rough = hurt("splitter"); l.tips = lip; l.extra = 1; l.share = 0.; l.open = !on("splitter"); out.push_back(piece(Ground, "splitter", {0, b.floor, (nose+lip+rear)/2}, DOWN, AHEAD, 1.50, nose+lip-rear, l)); }
    if (lip != 0.) { Look l; l.rough = hurt("splitter"); l.share = 0.; out.push_back(piece(Skin, "splitter", {0, b.floor+.009, nose+lip/2}, UP, AHEAD, 1.50, lip, l)); }          // the upper face of what stands out ahead of the nose; no hollow part behind it
    // Beside the wheels the gap opens into the wheel houses: 15 cm of height are free around the tyre (estimate).
    const Vec& size = a.part(a.id("floor_hatch")).size;
    for (const auto& [z, l_, house] : {std::array{1.38, .64, .15}, std::array{0., 2.12, 0.}, std::array{-1.28, .44, .15}}) {
        const double hatch = z == 0. ? size[0]*size[2]/(1.64*l_) : 0.; Look l; l.rough = std::min(1., hurt("floor")+hatch*hurt("floor_hatch")); l.extra = 1; l.share = house; l.open = !on("floor") ? 1. : hatch*!on("floor_hatch"); out.push_back(piece(Ground, "floor", {0, b.floor, z}, DOWN, AHEAD, 1.64, l_, l));          // the oil service hatch is a small share of the middle of the floor
    }
    { const double t = radians(v("diffuser_angle")), c = std::cos(t), s = std::sin(t); Look l; l.rough = hurt("diffuser"); l.extra = q("diffuser", "fins", 1); l.share = 0.; l.open = !on("diffuser"); out.push_back(piece(Ground, "diffuser", {0, b.floor+.30*s/c, -1.90}, {0, -c, -s}, {0, -s, c}, 1.32, .60/c, l)); }
    for (const auto& [s, g] : SIDES) if (const std::string p = "skirt."+s; on(p)) { Look l; l.thick = .012; l.rough = hurt(p); l.extra = q(p, "ledge"); out.push_back(piece(Skirt, p, {.902*g, v("skirt_gap."+s)*1e-3+.004*a.age_of(p)+.023, 0}, {g, 0, 0}, AHEAD, .046, 2.04, l)); }          // a skirt at the end of its life has lost 4 mm of its edge (estimate)
    // ---------- wings ----------
    for (const auto& [s, g] : SIDES) for (const auto& [e, x, y, z] : std::initializer_list<std::tuple<std::string, double, double, double>>{{"lower", .90, .300, 1.945}, {"upper", .93, .420, 1.885}})
        if (const std::string p = "canard_"+e+"."+s; on(p)) { const double t = radians(v("canard_angle_"+e+"."+s)); Look l; l.thick = .005; l.rough = hurt(p); out.push_back(piece(Free, p, {x*g, y, z}, {0, std::cos(t), std::sin(t)}, {0, -std::sin(t), std::cos(t)}, .06*q(p, "size"), .20, l)); }
    if (on("wing") && (on("wing_post.l") || on("wing_post.r"))) {
        const double y = .955+v("wing_height")*1e-3, z = -2.15+v("wing_setback")*1e-3, lean = 6*sum({hurt("wing_post.l"), hurt("wing_post.r")})/2;          // bent posts let the wing lean back
        const double t = radians(v("wing_angle")+1.17-lean), span = q("wing", "span"), chord = q("wing", "chord"); struct Plate { std::string s; double g, h; }; std::vector<Plate> plates; Sum tips;
        for (const auto& [s, g] : SIDES) if (const std::string p = "endplate."+s; on(p)) { plates.push_back({s, g, q(p, "height")*whole(p)*a.firm(p)}); tips.add(plates.back().h); }
        { Look l; l.thick = .022; l.camber = q("wing", "camber"); l.rough = hurt("wing"); l.tips = tips.value()/2; l.flap = on("gurney") ? q("gurney", "height")*whole("gurney") : 0.; l.flap_part = "gurney"; out.push_back(piece(Free, "wing", {0, y, z}, {0, std::cos(t), std::sin(t)}, {0, -std::sin(t), std::cos(t)}, span, chord, l)); }
        for (const Plate& e : plates) if (e.h > 0) { Look l; l.thick = .006; l.rough = hurt("endplate."+e.s); out.push_back(piece(Free, "endplate."+e.s, {span/2*e.g, y-.03, z}, {e.g, 0, 0}, AHEAD, e.h, .29, l)); }
        if (on("gurney")) out.push_back(piece(Free, "gurney", {0, y+.033, z-chord/2}, AHEAD, UP, span-.08, q("gurney", "height")));
        for (const auto& [s, g] : SIDES) if (const std::string p = "wing_post."+s; on(p)) { Look l; l.thick = .012; out.push_back(piece(Free, p, {.42*g, y-.13, -1.98}, {1, 0, 0}, AHEAD, .30, .13, l)); }
    }
    if (on("fin") && q("fin", "area") != 0.) { Look l; l.thick = .018; l.rough = hurt("fin"); out.push_back(piece(Free, "fin", {0, 1.06, -1.24}, {1, 0, 0}, AHEAD, q("fin", "area")/.95, .95, l)); }
    // ---------- what stands out ----------
    for (const auto& [s, g] : SIDES) if (const std::string p = "mirror."+s; on(p)) out.push_back(bluff(p, {.95*g, .86, .68}, q(p, "frontal"), .35+.4*hurt(p), .18));
    const auto wide = [&](const std::string& c) { return q("arch."+c, "area")*whole("arch."+c); };
    for (size_t k = 0; k < 4; k++) {
        const std::string c = CORNERS[k]; const double g = k%2 ? -1 : 1, z = k < 2 ? b.axle : -b.axle, hidden = k < 2 || wide(std::string("f")+c[1]) == 0. ? 1. : std::sqrt(book::shells::SHADOW.d());
        if (wide(c) != 0.) out.push_back(bluff("arch."+c, {1.01*g, .45, z}, wide(c), .25, .03, hidden));
        if (tyres[k] != 0.) out.push_back(bluff("", {b.half_track[k/2]*g, .065, z+.30}, tyres[k]*.13, .5, tyres[k], k < 2 ? 1. : .7));          // 13 cm of it stand below the floor of the arch; behind, in the wake of the front one
    }
    // A cracked trim, liner or lamp: 2 cm of torn edge stand out along .5 m at worst (estimate).
    for (const std::string c : {"arch.fl", "arch.fr", "arch.rl", "arch.rr", "wheel_arch.lf", "wheel_arch.rf", "wheel_arch.lr", "wheel_arch.rr", "headlight.l", "headlight.r", "rear_lights", "fin"}) {
        if (!on(c) || hurt(c) == 0.) continue;
        const bool fin = c == "fin", lamp = c[0] == 'h', left = ends(c, "fl") || ends(c, "rl") || ends(c, "lf") || ends(c, "lr") || ends(c, ".l"), front = ends(c, ".fl") || ends(c, ".fr") || ends(c, "lf") || ends(c, "rf") || lamp; const double g = c == "rear_lights" || fin ? 0 : left ? 1 : -1;
        out.push_back(bluff(c, {.95*g, fin ? 1.05 : .50, lamp ? 1.93 : front ? b.axle : fin ? -1.24 : g == 0 ? -2.24 : -b.axle}, .01*hurt(c), 1., .5, c == "rear_lights" ? .3 : 1.));
    }
    // ---------- air that goes through: outlets and what they hold back are estimates ----------
    const double shut = 1-v("radiator_tape")/100, core = q("radiator", "area")*shut, vent = on("vents") ? q("vents", "outlet") : .09; constexpr Vec rise{0, .94, -.34};
    if (core > 0) { const double held = .3+.9/power(core, 2); if (on("vents")) out.push_back(duct("vents", {0, .66, 1.58}, rise, vent*.35, held, 1)); out.push_back(duct("", {0, .20, .95}, BACK, std::max(.004, .030-.3*vent), held, 1)); }
    if (on("front_clam") && q("front_clam", "slots") != 0.) out.push_back(duct("front_clam", {0, .78, 1.40}, rise, q("front_clam", "slots")*.2, 1.5));
    out.push_back(duct("", {-.80, .30, -.70}, BACK, .006, .5+1/power(std::max(.1, q("oil_cooler", "area", 1.)), 2), 2));
    // The core resists with eight ram pressures (louvred fins 5 cm deep, estimate), here counted in those of its outlet of .018 m^2.
    for (const auto& [s, g] : SIDES) if (on("side_radiator."+s)) out.push_back(duct("side_radiator."+s, {.78*g, .53, -.62}, BACK, .018, .5+8*power(.018/.0624, 2), 1));
    for (const auto& [s, g] : SIDES) out.push_back(duct("", {.75*g, .42, -.95}, BACK, .007, .5+1/power(std::max(.1, q("intercooler."+s, "cool", 1.)), 2), 3));
    for (size_t k = 0; k < 4; k++) { const std::string c = CORNERS[k]; const double g = k%2 ? -1 : 1, flow = (on("brake_duct."+c) ? q("brake_duct."+c, "flow") : 1.)*v("duct_shutter."+c)/4; if (flow > 0) out.push_back(duct("", {b.half_track[k/2]*g, .30, k < 2 ? b.axle : -b.axle}, {g, 0, 0}, .0014*flow, .5)); }
    if (on("roof") && q("roof", "scoop") != 0.) { out.push_back(bluff("roof", {0, 1.16, -.15}, book::shells::SCOOP["area"].d(), .25, .36)); out.push_back(duct("roof", {0, 1.0, -1.9}, BACK, .012, 1., 3)); }
    // Small covers that the drawn skin does not know as pieces of their own: m2 on which the pressure there pulls, and where they face (estimates).
    static const std::vector<std::tuple<std::string, double, Vec>> COVERS{{"arch.fl", .05, {1, 0, 0}}, {"arch.fr", .05, {-1, 0, 0}}, {"arch.rl", .05, {1, 0, 0}}, {"arch.rr", .05, {-1, 0, 0}}, {"wheel_arch.lf", .35, DOWN}, {"wheel_arch.lr", .35, DOWN}, {"wheel_arch.rf", .35, DOWN}, {"wheel_arch.rr", .35, DOWN},
        {"rear_lights", .11, BACK}, {"headlight.l", .05, {0, .3, .95}}, {"headlight.r", .05, {0, .3, .95}}, {"vents", .25, UP}};
    for (const auto& [p, area, way] : COVERS) if (on(p)) { Look l; l.rough = hurt(p); out.push_back(piece(Cover, p, a.part(a.id(p)).centre, way, std::fabs(way[2]) < .5 ? AHEAD : UP, std::sqrt(area), std::sqrt(area), l)); }
    if (out.size() > MOST) throw std::invalid_argument("Too many pieces");
    return out;
}
}
