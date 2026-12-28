#pragma once
#include "solid.hpp"
namespace phys {
// Modified Newton step: reuse the SPD tangent briefly; evaluate residuals and impulse directions afresh.
template<int N> struct Block {
 double lower[N][N]{},invD[N]{},compliance[N]{},weight[N]{},last_h=0;
 V direction[N]{};int remaining=0;unsigned seated=0;
 void factor(Body& a,Body& b,Row (&row)[N],const V (&n)[N],const V (&u)[N],const V (&v)[N],double h){
   V iu[N],iv[N];double D[N];
   for(int i=0;i<N;i++){auto& r=row[i];double k=r.k*r.joint->factor,c=r.c*std::sqrt(r.joint->factor);
    compliance[i]=1/(h*(c+h*k));weight[i]=k/(c+h*k);direction[i]=r.n;
    iu[i]=a.inv_world*u[i];iv[i]=b.inv_world*v[i];
    for(int j=0;j<=i;j++){
     double elem=(a.im+b.im)*dot(n[i],n[j])+dot(u[i],iu[j])+dot(v[i],iv[j]);
     for(int k=0;k<j;k++)elem-=lower[i][k]*lower[j][k]*D[k];
     if(i==j){D[i]=elem+compliance[i];invD[i]=1/D[i];}
     else lower[i][j]=elem*invD[j];}}
  remaining=24;last_h=h;
 }
 bool apply(Body& a,Body& b,Row (&row)[N],double h,bool fresh,V* transmitted=nullptr,bool known_tight=false){
  V u[N],v[N];double rhs[N];bool rebuild=fresh || remaining<=0 || h!=last_h;
  for(int i=0;i<N;i++){auto& r=row[i];auto& j=*r.joint;
   if(!known_tight && (j.broken || j.play || j.factor<=0))return false;
   u[i]=cross(r.ra,r.n);v[i]=cross(r.rb,r.n);
   rebuild|=dot(r.n,direction[i])<.99998;}
  if(rebuild){
   V n[N];for(int i=0;i<N;i++)n[i]=row[i].n;
   factor(a,b,row,n,u,v,h);}

  --remaining;
  for(int i=0;i<N;i++){auto& r=row[i];
   rhs[i]=-dot(b.v-a.v,r.n)-dot(b.w,v[i])+dot(a.w,u[i])-weight[i]*(r.error-r.joint->offset);
   for(int j=0;j<i;j++)rhs[i]-=lower[i][j]*rhs[j];}
  double inv_h=1/h;
  for(int i=N-1;i>=0;i--){rhs[i]*=invD[i];for(int j=i+1;j<N;j++)rhs[i]-=lower[j][i]*rhs[j];
   double force=std::abs(rhs[i]*inv_h);auto& joint=*row[i].joint;
   if(force>std::min(joint.limit,joint.strength) || (row[i].room>0 && rhs[i]>row[i].compression*h)){remaining=0;return false;}}
  V p{},ta{},tb{};
  for(int i=0;i<N;i++){p+=row[i].n*rhs[i];ta+=u[i]*rhs[i];tb+=v[i]*rhs[i];row[i].demand=row[i].applied=rhs[i]*inv_h;row[i].joint->peak=std::abs(row[i].applied);}
  if(transmitted)*transmitted=p;
  a.impulse(-p,-ta);b.impulse(p,tb);return true;
 }
 // The same for constraints with play. One that is inside its gap takes no part; one that has reached its stop pulls from there. The tangent is
 // built again when a stop is reached or left.
 bool apply_loose(Body& a,Body& b,Row (&row)[N],double h,V* transmitted=nullptr){
  V n[N],u[N],v[N];double rhs[N];bool rebuild=remaining<=0 || h!=last_h;unsigned now=0;
  for(int i=0;i<N;i++){auto& r=row[i];auto& j=*r.joint;
   if(j.broken || j.factor<=0)return false;
   u[i]=cross(r.ra,r.n);v[i]=cross(r.rb,r.n);n[i]=r.n;
   const double x=r.error-j.offset,rate=dot(b.v-a.v,r.n)+dot(b.w,v[i])-dot(a.w,u[i]),reach=deadband(x,j.play);
   if(j.play==0 || reach!=0 || std::abs(x+h*rate)>j.play){now|=1u<<i;rhs[i]=rate;weight[i]=reach;}
   else {n[i]=u[i]=v[i]={};rhs[i]=weight[i]=0;}
   rebuild|=dot(r.n,direction[i])<.99998;}
  double reach[N];for(int i=0;i<N;i++)reach[i]=weight[i];
  if(rebuild || now!=seated){factor(a,b,row,n,u,v,h);seated=now;}
  else for(int i=0;i<N;i++){const auto& r=row[i];const double k=r.k*r.joint->factor;weight[i]=k/(r.c*std::sqrt(r.joint->factor)+h*k);}
  --remaining;
  for(int i=0;i<N;i++){rhs[i]=-rhs[i]-weight[i]*reach[i];
   for(int j=0;j<i;j++)rhs[i]-=lower[i][j]*rhs[j];}
  const double inv_h=1/h;
  for(int i=N-1;i>=0;i--){rhs[i]*=invD[i];for(int j=i+1;j<N;j++)rhs[i]-=lower[j][i]*rhs[j];
   const double force=std::abs(rhs[i]*inv_h);const auto& joint=*row[i].joint;
   if(force>std::min(joint.limit,joint.strength) || (row[i].room>0 && rhs[i]>row[i].compression*h)){remaining=0;return false;}}
  V p{},ta{},tb{};
  for(int i=0;i<N;i++){p+=n[i]*rhs[i];ta+=u[i]*rhs[i];tb+=v[i]*rhs[i];row[i].demand=row[i].applied=rhs[i]*inv_h;row[i].joint->peak=std::abs(row[i].applied);}
  if(transmitted)*transmitted=p;
  a.impulse(-p,-ta);b.impulse(p,tb);return true;
 }
};
}
