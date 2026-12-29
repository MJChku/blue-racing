// Laminates and sizes of the body panels, worked out from their geometry. SI units.
//
// Areas and lengths are measured on the drawn shapes with tools/measure_shells.mjs. Laws are named where they are used; what is an
// estimate says so. Drag, downforce and side areas are force over dynamic pressure, m^2.
#pragma once
#include "geometry.hpp"
#include "materials.hpp"
namespace game::book::shells {
using geometry::HALF_BODY;
using materials::MATERIALS; using materials::density;
// Material: thickness of the outer and of the inner skin, m. Hand-laid glass fibre and sheet that a panel beater can form.
inline const V SKINS = D("carbon"_k = L("carbon", .0016, .0012), "fibreglass"_k = L("glass fibre", .0020, .0015), "aluminium"_k = L("alloy", .0012, .0010));
// Mass of the two skins of a panel with these areas, m^2.
inline V skins(V kind, V outer, V inner) { const V v1 = SKINS[kind]; V m = v1[0]; V a = v1[1]; V b = v1[2]; return density(m)*(outer*a+inner*b); }
inline const V PRESSURE = 900., RIB = .35;        // Pa of suction on a panel at 250 km/h (about .3 q), and m between its ribs
// m that a panel lifts between its ribs at 250 km/h: a simply supported square plate, w = .0443 p a^4 / (E t^3) (Timoshenko).
inline V bulge(V kind) { const V v2 = SKINS[kind]; V m = v2[0]; V t = v2[1]; return .0443*PRESSURE*to_the(RIB, 4)/(MATERIALS[m][1]*to_the(t, 3)); }
// Area of the steps that a softer panel leaves along its shut lines, m^2.
inline V step(V kind, V length) { return round(length*max(0., bulge(kind)-bulge("carbon")), 5); }
// The same panel in carbon, glass fibre and aluminium. `mass` in carbon includes frames, latches and hinges, which stay.
inline V materials(V mass, V outer, V inner, V line, V share = .72) {
    V metal = mass-skins("carbon", outer, inner)+skins("aluminium", outer, inner);
    return L(L("carbon", "Carbon", mass, "", D()), L("fibreglass", "Glass fibre", mass/share, "Heavier and softer, but cheap to patch", D("step"_k = step("fibreglass", line))),
        L("aluminium", "Aluminium", metal, "Sheet metal: heavier than carbon, dents instead of cracking", D("step"_k = step("aluminium", line))));
}
// ---------- wheel arches ----------
inline const V ARCH = D("front"_k = D("wide"_k = .045, "area"_k = .0066), "rear"_k = D("wide"_k = .050, "area"_k = .0127));        // m wider, and m^2 of frontal area each
inline const V SHADOW = .48;        // share of a rear arch that stands out beyond a wide front arch when seen from ahead
inline const V STANDARD_TYRE = D("f"_k = .265, "r"_k = .305);        // m wide
inline const V LIMIT = D("front"_k = HALF_BODY, "rear"_k = HALF_BODY);        // m from the middle of the car to where the tyre begins to touch the standard arch
// ---------- long tail ----------
inline const V TAIL = D("length"_k = .24, "taper"_k = radians(9), "width"_k = 1.71, "height"_k = .62, "side"_k = .154);
// ---------- fin ----------
inline const V FIN = D("short"_k = D("area"_k = .074, "mass"_k = .9), "tall"_k = D("area"_k = .216, "mass"_k = 1.7));
// ---------- roof scoop ----------
inline const V SCOOP = D("area"_k = .029, "capture"_k = .020);
}
