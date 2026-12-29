// Data of threaded fasteners, and what a mechanic feels at the wrench. How a screw turns, stretches, loosens and breaks is in physics/fastening.hpp.
//
// The helix is an inclined plane wrapped round a cylinder. With pitch p, pitch radius r2, half flank angle 30 deg and head bearing radius rh:
//     tightening torque = F (p/2pi + mu r2/cos30 + mu rh),   loosening torque = F (-p/2pi + mu r2/cos30 + mu rh)
// Bolt stiffness is E A / L, reduced because the clamped parts, washers and threads also give (MEMBERS, an estimate).
#pragma once
#include "value.hpp"
namespace game::book::threads {
// Coarse and fine ISO threads: pitch, hexagon across flats, socket key (mm).
inline const V THREADS = D("M4x0.7"_k = L(.7, 7, 3), "M5x0.8"_k = L(.8, 8, 4), "M6x1"_k = L(1., 10, 5), "M8x1.25"_k = L(1.25, 13, 6), "M10x1.5"_k = L(1.5, 16, 8), "M10x1"_k = L(1., 16, 8), "M12x1.75"_k = L(1.75, 18, 10),
    "M12x1.25"_k = L(1.25, 18, 10), "M12x1.5"_k = L(1.5, 19, 10), "M14x1.5"_k = L(1.5, 21, 12), "M14x1.25"_k = L(1.25, 16, 12), "M16x1.5"_k = L(1.5, 24, 14), "M18x1.5"_k = L(1.5, 27, 14), "M20x1.5"_k = L(1.5, 30, 17),
    "M22x1.5"_k = L(1.5, 32, 17), "M30x1.5"_k = L(1.5, 46, 22), "M60x1.5"_k = L(1.5, 75, 0));
// Minimum yield and tensile strength (MPa) and modulus (GPa). ISO 898-1 steel, ISO 3506 stainless, typical values for the rest.
inline const V GRADES = D("8.8"_k = L(640, 800, 205), "10.9"_k = L(940, 1040, 205), "12.9"_k = L(1100, 1220, 205), "A4-70"_k = L(450, 700, 193), "Ti"_k = L(860, 930, 114), "brass"_k = L(200, 340, 100), "7075"_k = L(430, 500, 71));
inline const V FRICTION = .12;        // lightly oiled steel
inline const V MEMBERS = .25;        // stiffness left after clamped parts, washers and threads (estimate)
// ISO 898-1 tensile stress area, m^2 from mm.
inline V stress_area(V d, V p) { return PI/4*to_the(d-.938194*p, 2)*1e-6; }
// Torque per newton of clamp (m) when tightening and when loosening.
inline V torque_constants(V d, V p, V mu = FRICTION) {
    V helix = p/TAU; V rub = mu*((d-.649519*p)/2/cos(PI/6)+.65*d);
    return L((helix+rub)*1e-3, (rub-helix)*1e-3);
}
// Pitch, diameter (mm), yield load, breaking load (N), clamp per turn (N), plastic turns before it breaks.
inline V constants(V thread, V grade, V length) {
    V p = THREADS[thread][0]; V d = real(slice(thread, 1).split("x")[0]); V a = stress_area(d, p); const V v1 = GRADES[grade]; V low = v1[0]; V high = v1[1]; V e = v1[2];
    V per = MEMBERS*e*1e9*a/((length+.8*d)*1e-3)*p*1e-3;
    return L(p, d, low*1e6*a, high*1e6*a, per, .35+.006*length/p);
}
// Bolt fatigue after VDI 2230-1 for threads rolled before heat treatment. The preload does not change that endurance limit; what counts is how far the bolt load swings.
inline const V NOTCH = D("7075"_k = .4, "brass"_k = .4, "Ti"_k = .9, "A4-70"_k = .9);        // endurance of a thread against the steel grades (estimates)
// Stress amplitude in Pa on the stress area that a thread of d mm stands for 2 million cycles.
inline V endurance(V d, V grade) { return .85*(150/d+45)*1e6*NOTCH.get(grade, 1.); }
}
