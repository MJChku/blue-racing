// A rigid part on a group of bolts, with its load at some distance from them: the elastic method for eccentric bolt groups (Shigley, Mechanical
// Engineering Design, 8-12). Each bolt takes an equal share of the force, and of its moment a share that grows with its distance from the middle
// of the group. So a door that hangs on two bolts at one edge loads them many times harder than its weight and the wind alone would.
#include "internal.hpp"
// points: x, y, z of each bolt; at: where the load acts; grip: friction radius of a bolt head, which is all that a single bolt has against a moment, m.
// Returns the load on the worst bolt as a multiple of the equal share.
extern "C" double engine_lever(const double* points,int n,const double at[3],double grip){
 if(!points||!at||n<1||!(grip>0))return -1;
 V middle{};for(int i=0;i<n;i++)middle+=vec(points+3*i)*(1./n);
 const double arm=norm(vec(at)-middle);double square=0,far=0;
 for(int i=0;i<n;i++){const V r=vec(points+3*i)-middle;const double d=dot(r,r)+grip*grip;square+=d;far=std::max(far,d);}
 return 1+n*arm*std::sqrt(far)/square;
}
