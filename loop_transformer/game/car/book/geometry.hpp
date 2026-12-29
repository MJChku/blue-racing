// Hard points in car space (+X left, +Y up, +Z forward, origin on the ground midway between the axles).
//
// Car space equals the space of race/assets/car.glb minus MODEL_OFFSET. The main dimensions are those of a real car of this class:
// tracks 1.70 m in front and 1.66 m behind, wheelbase 2.80 m, body 2.00 m wide over the rear arches, 4.60 m long and 1.13 m high.
// The pick-up points are our own design.
#pragma once
#include "value.hpp"
namespace game::book::geometry {
inline const V MODEL_OFFSET = L(0., .041, .0865);        // model position = car position + this
inline const V HALF_TRACK = L(.85, .83), AXLE = 1.40;        // front and rear wheel centres from the centre line; half the wheelbase
inline const V HALF_BODY = 1.00, NOSE = 2.255, TAIL = -2.345, ROOF = 1.132, FLOOR = .058;        // widest point of the body, its ends, its roof and its flat floor
// Left half of the body seen from above at the height of a guard rail, x and z from nose to tail (tools/body/positions.json).
inline const V OUTLINE = L(L(0, 2.255), L(.35, 2.19), L(.629, 2.10), L(.816, 2.00), L(.918, 1.90), L(.985, 1.70), L(1.00, 1.40), L(.960, 1.00), L(.887, .20), L(.927, -.50), L(1.00, -1.55), L(.953, -1.90), L(.886, -2.10), L(.806, -2.20), L(0, -2.345));
inline const V WHEEL_Y = .343;
// What opens turns about these: a point on the hinge, its axis, and how far it opens, rad. The door stands on two hinges in its front edge, the upper one further out, so its
// rear edge rises. The clamshell tips forward about two hinges on the front crash structure. race/car.js and tools/shop/moving.mjs read them from the catalogue.
inline const V HINGES = D("door.l"_k = L(L(.885, .40, .86), L(0, 1, 0), -1.22), "door.r"_k = L(L(-.885, .40, .86), L(0, 1, 0), 1.22), "front_clam"_k = L(L(0, .085, 2.200), L(1, 0, 0), .60));
inline const V DRIVER = L(.35, .42, .357);        // mass centre of the driver, on the left of two seats (tools/body/positions.json)
inline const V LINK = L("lower_front", "lower_rear", "upper_front", "upper_rear", "tie");
inline const V RODS = L(.014, .014, .011, .011, .010);        // outer radius of each link tube, m
inline const V WALL = D("steel"_k = .002, "titanium"_k = .0025);        // its wall
inline const V LINK_NAMES = L("Lower front link", "Lower rear link", "Upper front link", "Upper rear link", "Tie rod");
// Left side, per axle: (inner, outer) for each link. The right side is mirrored.
inline const V FRONT = L(L(L(.370, .180, 1.560), L(.770, .186, 1.422)), L(L(.370, .174, 1.220), L(.770, .186, 1.392)),
    L(L(.420, .459, 1.500), L(.732, .500, 1.383)), L(L(.420, .445, 1.200), L(.732, .500, 1.353)),
    L(L(.380, .197, 1.525), L(.785, .210, 1.525)));
inline const V REAR = L(L(L(.330, .173, -1.130), L(.750, .176, -1.375)), L(L(.330, .159, -1.520), L(.750, .176, -1.405)),
    L(L(.390, .4355, -1.170), L(.715, .500, -1.390)), L(L(.390, .4255, -1.500), L(.715, .500, -1.420)),
    L(L(.355, .2153, -1.535), L(.765, .240, -1.535)));
// Top, fraction along the lower arm, and how far the foot stands from the middle of the arm along the car. In front the spring passes behind the upper front link, behind it stands
// ahead of the drive shaft. The engine takes only the way from foot to top and the fraction: both ends moved together change nothing.
inline const V COIL = L(L(L(.490, .625, 1.385), .75, -.015), L(L(.440, .645, -1.335), .75, .060));
inline const V ARB_LINK = .535;        // where the drop links of the anti-roll bars stand on the lower arms, from the centre line
inline V mirror(V p, V s) { return L(p[0]*s, p[1], p[2]); }
// Inner points, outer points, wheel centre, coil top, coil bottom and coil fraction of corner k.
inline V corner(V k) {
    V s = V(mod(k, 2) == 0 ? 1 : -1); V ends = k < 2 ? FRONT : REAR;
    V inner = each(ends, [&](V a, V) { return mirror(a, s); }); V outer = each(ends, [&](V, V b) { return mirror(b, s); });
    const V v1 = COIL[floordiv(k, 2)]; V top = v1[0]; V f = v1[1]; V along = v1[2]; top = mirror(top, s);
    V lo = each(range(3), [&](V i) { return (inner[0][i]+inner[1][i])/2; }); V hi = each(range(3), [&](V i) { return (outer[0][i]+outer[1][i])/2; });
    return L(inner, outer, L(HALF_TRACK[floordiv(k, 2)]*s, WHEEL_Y, k < 2 ? AXLE : -AXLE), top, each(range(3), [&](V i) { return lo[i]+(hi[i]-lo[i])*f+along*(i == 2); }), f);
}
}
