// The metal of each drawn part, as race/partmesh.js builds it: for its balance and inertia, and for the convex pieces with which it touches others.
// Panels taken from car.glb have no solid here.
#pragma once
#include "tables.hpp"

namespace game::car {
struct Mat { double m[3][3]; };
inline constexpr Mat ONE = {{{1,0,0},{0,1,0},{0,0,1}}};
// Products as the library behind numpy rounds them, so that the numbers of the parts stay what they were.
Mat operator*(const Mat& a, const Mat& b);
Vec operator*(const Mat& a, const Vec& v);
Mat turned(const Mat& a);                                              // the transpose
Mat rotation(const Vec& r);                                            // three.js Euler XYZ: Rx Ry Rz
double length(const Vec&);
using Matter = std::array<double, 14>;                                 // a row of engine_matter: kind, density, three places or axes, size
struct Solid {                                                         // one simple shape in the axes of its part
    enum Is { Other, Box, Cylinder } is = Other; Vec at{}, along{}, half{}; double r = 0., l = 0.; Mat turn = ONE; std::vector<Matter> matter;
};
struct Piece { Solid solid; Mat axis; Vec at; };                       // where a shape stands in its part
std::vector<Piece> pieces(const V& mesh);                              // all shapes of a drawn part. Without what slides through it, see `arm`
std::vector<Matter> matter(const V& part);                             // where the metal of a drawn part is, in the axes of the car. Shapes marked `extra` do not count
std::vector<Matter> block(const Vec& size, const Vec& at, double density = 1.);
std::vector<Matter> bar(const Vec& a, const Vec& b, double r, double density = 1.);
}
