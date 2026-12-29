// Material data and the few shape formulas the catalogue needs. SI units.
//
// Densities, moduli and strengths are handbook values for typical alloys; `mass` of a casting uses a `fill` share, which is an estimate.
#pragma once
#include "value.hpp"
namespace game::book::materials {
// density kg/m3, Young's modulus Pa, shear modulus Pa, yield Pa, heat capacity J/kg K
inline const V MATERIALS = D("steel"_k = L(7850, 205e9, 80e9, 420e6, 475), "spring steel"_k = L(7850, 206e9, 79.3e9, 1500e6, 475), "chromoly"_k = L(7850, 205e9, 80e9, 700e6, 475),
    "alloy"_k = L(2700, 70e9, 26e9, 275e6, 900), "alloy 7075"_k = L(2810, 71e9, 26.9e9, 500e6, 870), "cast alloy"_k = L(2680, 72e9, 27e9, 230e6, 880), "magnesium"_k = L(1800, 45e9, 17e9, 160e6, 1020),
    "iron"_k = L(7200, 120e9, 48e9, 250e6, 460), "titanium"_k = L(4430, 114e9, 43e9, 860e6, 526), "copper"_k = L(8900, 120e9, 45e9, 70e6, 385), "brass"_k = L(8500, 100e9, 37e9, 200e6, 380), "inconel"_k = L(8190, 200e9, 77e9, 1030e6, 435),
    "carbon"_k = L(1580, 70e9, 5e9, 600e6, 900), "carbon ceramic"_k = L(2350, 30e9, 12e9, 40e6, 1100), "plastic"_k = L(1140, 2.5e9, .9e9, 60e6, 1500), "rubber"_k = L(1150, 5e6, 1.7e6, 15e6, 1900),
    "glass fibre"_k = L(1850, 20e9, 4e9, 200e6, 1100), "friction iron"_k = L(4500, 10e9, 4e9, 30e6, 800), "glass"_k = L(2500, 70e9, 29e9, 45e6, 840), "foam"_k = L(60, 5e6, 2e6, 1e5, 1400), "leather"_k = L(900, 1e8, 4e7, 1e7, 1500));
inline const V CONDUCTIVITY = D("iron"_k = 48., "carbon ceramic"_k = 35.);        // W/(m K); iron as measured by Zedi (2018), table 1; the other an estimate for C/SiC
inline const V ULTIMATE = D("chromoly"_k = 850e6, "titanium"_k = 930e6);        // tensile strength, Pa
inline V tube_area(V r, V inner) { return PI*(r*r-inner*inner); }
inline V tube_second(V r, V inner) { return PI/4*(to_the(r, 4)-to_the(inner, 4)); }
inline V density(V m) { return MATERIALS[m][0]; }
inline V shear(V m) { return MATERIALS[m][2]; }
inline V rod_volume(V r, V l, V inner = 0.) { return PI*(r*r-inner*inner)*l; }
inline V rod_mass(V m, V r, V l, V inner = 0.) { return density(m)*rod_volume(r, l, inner); }
inline V plate_mass(V m, V x, V y, V z, V fill = 1.) { return density(m)*x*y*z*fill; }
// Coil spring: k = G d^4 / (8 D^3 n) for close-coiled round wire (Shigley, Mechanical Engineering Design, ch. 10).
inline V coil_rate(V wire, V coil, V active, V m = "spring steel") { return shear(m)*to_the(wire, 4)/(8*to_the(coil, 3)*active); }
inline V coil_mass(V wire, V coil, V turns, V m = "spring steel") { return density(m)*PI*to_the(wire, 2)/4*PI*coil*turns; }
inline V coil_solid(V wire, V turns) { return wire*turns; }
// Torsion bar: k = G J / L; with an arm of length a the rate at its end is k / a^2.
inline V tube_polar(V r, V inner) { return PI/2*(to_the(r, 4)-to_the(inner, 4)); }
inline V torsion_rate(V r, V inner, V length, V m = "chromoly") { return shear(m)*tube_polar(r, inner)/length; }
// Blade in bending: k = 3 E I / a^3. A blade turned by an angle has an inertia between its flat and upright values.
inline V blade_rate(V thick, V wide, V arm, V angle, V m = "spring steel") {
    V flat = wide*to_the(thick, 3)/12; V up = thick*to_the(wide, 3)/12;
    return 3*MATERIALS[m][1]*(flat*to_the(cos(angle), 2)+up*to_the(sin(angle), 2))/to_the(arm, 3);
}
}
