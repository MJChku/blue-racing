#pragma once
#include "elements.hpp"

// How uniform matter is spread in a body: its amount, and the first and second moments of place about the origin. All three simply add up,
// a hole counts with a negative amount, and the inertia follows from them: I = tr(S) 1 - S.
namespace phys {
inline M outer(V a,V b){return {a*b.x,a*b.y,a*b.z};}
inline M scaled(M a,double k){return {a.x*k,a.y*k,a.z*k};}
inline M inertia_of(M s){const double t=s.x.x+s.y.y+s.z.z;return diag({t,t,t})+scaled(s,-1);}
struct Spread {
 double amount=0;V first{};M second=diag({});
 void add(double q,V centre,M own){amount+=q;first+=centre*q;second=second+own+scaled(outer(centre,centre),q);}   // `own` is the second moment about its centre
 V centre()const{return first/amount;}
 M inertia()const{const V c=centre();return inertia_of(second+scaled(outer(c,c),-amount));}     // about the centre
};
// A block with its sides along `turn`.
inline void block(Spread& to,double density,V centre,M turn,V size){
 const double q=density*size.x*size.y*size.z;to.add(q,centre,turn*diag(V{size.x*size.x,size.y*size.y,size.z*size.z}*(q/12))*transpose(turn));}
// A round bar or tube about `axis`: l^2/12 along it, (r^2 + inner^2)/4 across it.
inline void round_bar(Spread& to,double density,V centre,V axis,double radius,double inner,double length){
 const double q=density*pi*(radius*radius-inner*inner)*length,side=q*(radius*radius+inner*inner)/4;
 to.add(q,centre,diag({side,side,side})+scaled(outer(axis,axis),q*length*length/12-side));}
// A flat triangle of sheet: S = A/12 (sum of v v^T + 9 g g^T) about any origin, g the middle.
inline void sheet(Spread& to,double weight,V a,V b,V c){
 const double q=weight*.5*norm(cross(b-a,c-a));const V g=(a+b+c)/3;a=a-g;b=b-g;c=c-g;
 to.add(q,g,scaled(outer(a,a)+outer(b,b)+outer(c,c),q/12));}
// Liquid in an upright box stands as high as it fills it.
inline double filled_height(double volume,double plan){return plan>0?volume/plan:0;}
}
