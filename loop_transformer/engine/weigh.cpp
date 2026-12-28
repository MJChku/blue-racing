// What the parts weigh together: engine_matter spreads one part over its shape, engine_weigh puts the parts at their places.
#include <cmath>
#include <vector>
#include "../physics/matter.hpp"
namespace weighing {
using namespace phys;
inline V three(const double* p){return {p[0],p[1],p[2]};}
inline void give(double* q,V c,M i){q[0]=c.x;q[1]=c.y;q[2]=c.z;q[3]=i.x.x;q[4]=i.y.y;q[5]=i.z.z;q[6]=i.x.y;q[7]=i.y.z;q[8]=i.z.x;}
}
#pragma GCC visibility push(default)
// Rows of 14: kind, density, centre, x axis, y axis, size. 0 a block; 1 a round bar along y with radius, inner radius, length; 2 a triangle of sheet with
// its corners and thickness in place of the rest. Gives the centre and the inertia of 1 kg about it: xx yy zz xy yz zx.
extern "C" int engine_matter(const double* p,int n,double* q){
 using namespace weighing;Spread s;
 for(int i=0;i<14*n;i++)if(!std::isfinite(p[i]))return -1;
 for(int i=0;i<n;i++,p+=14){
  const V at=three(p+2),x=three(p+5),y=three(p+8);
  if(p[0]==0)block(s,p[1],at,{x,y,cross(x,y)},three(p+11));
  else if(p[0]==1)round_bar(s,p[1],at,y,p[11],p[12],p[13]);
  else if(p[0]==2)sheet(s,p[1]*p[11],at,x,y);
  else return -2;}
 if(!(s.amount>0))return -3;
 give(q,s.centre(),scaled(s.inertia(),1/s.amount));return 0;
}
// Rows of 11: body, mass, centre, inertia of 1 kg. Gives each body its mass, centre and inertia about it; an empty body gets zeros.
extern "C" int engine_weigh(const double* p,int n,int bodies,double* q){
 using namespace weighing;std::vector<MassProperties> all(bodies);
 for(int i=0;i<11*n;i++)if(!std::isfinite(p[i]))return -1;
 for(int i=0;i<n;i++,p+=11){
  const int b=int(p[0]);if(b<0 || b>=bodies || p[1]<0)return -2;
  all[b].add(p[1],three(p+2),scaled({{p[5],p[8],p[10]},{p[8],p[6],p[9]},{p[10],p[9],p[7]}},p[1]));}
 for(int i=0;i<bodies;i++,q+=10){q[0]=all[i].mass;if(all[i].mass>0)give(q+1,all[i].centre(),all[i].central());else std::fill(q+1,q+10,0.);}
 return 0;
}
#pragma GCC visibility pop
