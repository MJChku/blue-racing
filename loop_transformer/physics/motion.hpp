#pragma once
#include <algorithm>
#include <cmath>
#include <cstddef>

namespace phys {
constexpr double pi=3.14159265358979323846;
struct V { double x=0,y=0,z=0; };
inline V operator+(V a,V b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline V operator-(V a,V b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline V operator-(V a){return {-a.x,-a.y,-a.z};}
inline V operator*(V a,double b){return {a.x*b,a.y*b,a.z*b};}
inline V operator/(V a,double b){return a*(1/b);}
inline V& operator+=(V& a,V b){return a=a+b;}
inline double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline double norm(V a){return std::sqrt(dot(a,a));}
inline V unit(V a){double n=norm(a);return n>1e-15?a/n:V{};}
struct Q {double w=1,x=0,y=0,z=0;};
inline Q conj(Q q){return {q.w,-q.x,-q.y,-q.z};}
inline Q operator*(Q a,Q b){return {a.w*b.w-a.x*b.x-a.y*b.y-a.z*b.z,
 a.w*b.x+a.x*b.w+a.y*b.z-a.z*b.y,a.w*b.y+a.y*b.w+a.z*b.x-a.x*b.z,
 a.w*b.z+a.z*b.w+a.x*b.y-a.y*b.x};}
inline Q normalized(Q q){
 double square=q.w*q.w+q.x*q.x+q.y*q.y+q.z*q.z,d=square-1;
 // At small rotation increments the omitted term is < 3e-17.
 double n=std::abs(d)<1e-4?1+d*(-.5+d*(.375-.3125*d)):1/std::sqrt(square);
 return {q.w*n,q.x*n,q.y*n,q.z*n};}
inline Q rotation(V axis,double angle){V a=unit(axis)*std::sin(angle/2);return {std::cos(angle/2),a.x,a.y,a.z};}
struct M {V x{1,0,0},y{0,1,0},z{0,0,1};};
[[gnu::always_inline]] inline V operator*(const M& m,V a){
 return {m.x.x*a.x+m.y.x*a.y+m.z.x*a.z,
         m.x.y*a.x+m.y.y*a.y+m.z.y*a.z,
         m.x.z*a.x+m.y.z*a.y+m.z.z*a.z};
}
inline M operator*(const M& a,const M& b){return {a*b.x,a*b.y,a*b.z};}
inline M transpose(M a){return {{a.x.x,a.y.x,a.z.x},{a.x.y,a.y.y,a.z.y},{a.x.z,a.y.z,a.z.z}};}
inline M inverse(M a){V x=cross(a.y,a.z),y=cross(a.z,a.x),z=cross(a.x,a.y);double d=dot(a.x,x);
 return transpose({x/d,y/d,z/d});}
inline M basis(Q q){double x=q.x,y=q.y,z=q.z,w=q.w;
 return {{1-2*(y*y+z*z),2*(x*y+w*z),2*(x*z-w*y)},
 {2*(x*y-w*z),1-2*(x*x+z*z),2*(y*z+w*x)},
 {2*(x*z+w*y),2*(y*z-w*x),1-2*(x*x+y*y)}};}
inline M diag(V v){return {{v.x,0,0},{0,v.y,0},{0,0,v.z}};}
inline M operator+(M a,M b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline M offset_inertia(double m,V p){return { (V{dot(p,p),0,0}-p*p.x)*m,
 (V{0,dot(p,p),0}-p*p.y)*m,(V{0,0,dot(p,p)}-p*p.z)*m};}

struct Body {
 double mass=1,im=1;
 V p{},v{},L{},w{}; Q q{}; M R{},inv_local{},inv_world{};
 bool principal=true;
 void mark_inertia(){principal=inv_local.x.y==0 && inv_local.x.z==0 && inv_local.y.z==0;}
 void update_inverse(){
  M left=principal?M{R.x*inv_local.x.x,R.y*inv_local.y.y,R.z*inv_local.z.z}:R*inv_local;
  // Inertia is symmetric. Form the six independent components of R I⁻¹ Rᵀ.
  V x=left*V{R.x.x,R.y.x,R.z.x};
  double yy=left.x.y*R.x.y+left.y.y*R.y.y+left.z.y*R.z.y;
  double zy=left.x.z*R.x.y+left.y.z*R.y.y+left.z.z*R.z.y;
  double zz=left.x.z*R.x.z+left.y.z*R.y.z+left.z.z*R.z.z;
  inv_world={x,{x.y,yy,zy},{x.z,zy,zz}};
 }
 void sync(){R=basis(q);update_inverse();w=inv_world*L;}
 void set_mass(double m,M inertia){mass=m;im=m>0?1/m:0;inv_local=m>0?inverse(inertia):diag({});mark_inertia();sync();}
 void redistribute(double m,M inertia,V local_shift){
  V old_w=w,delta=R*local_shift;p+=delta;v+=cross(w,delta);
  set_mass(m,inertia);L=R*(inertia*(transpose(R)*old_w));w=old_w;
 }
 V point(V local) const{return p+R*local;}
 V velocity(V arm) const{return v+cross(w,arm);}
 [[gnu::always_inline]] void impulse(V j,V moment){v+=j*im;L+=moment;w+=inv_world*moment;}
 void at(V j,V arm){impulse(j,cross(arm,j));}
 void advance(double h){
  if(!im)return;
  p+=v*h;
  // Midpoint angular velocity from Euler's equation at constant spatial momentum.
  V mid=w+(inv_world*cross(L,w))*(.5*h);
  q=normalized(Q{1,mid.x*h*.5,mid.y*h*.5,mid.z*h*.5}*q);sync();
 }
 V advance_axial(double h,V local_axis,double momentum){
  V axis=R*local_axis,total=L+axis*momentum;
  V mid=w+(inv_world*cross(total,w))*(.5*h);
  p+=v*h;q=normalized(Q{1,mid.x*h*.5,mid.y*h*.5,mid.z*h*.5}*q);
  R=basis(q);axis=R*local_axis;L=total-axis*momentum;update_inverse();w=inv_world*L;return axis;
 }
 double kinetic()const{return .5*(mass*dot(v,v)+dot(L,w));}
};
inline V surface_gravity(double gm,double radius,V up){return up*(-gm/(radius*radius));}
inline double power(V f,V v){return dot(f,v);}
struct Ledger {
 V momentum{},angular{};double kinetic=0,potential=0,heat=0,deformation=0,sound=0,work=0,numerical=0;
 void observe(const Body& b,V g={}){momentum+=b.v*b.mass;angular+=b.L+cross(b.p,b.v*b.mass);
  kinetic+=b.kinetic();potential-=b.mass*dot(g,b.p);}
 double balance()const{return kinetic+potential+heat+deformation+sound+numerical-work;}
};
struct Clock {
 double step=.0005,remainder=0,time=0;
 template<class F> void advance(double dt,F tick){
  if(!(dt>=0 && std::isfinite(dt) && step>0))return;
  double duration=remainder+dt;
  auto count=std::floor(duration/step+1e-12);
  for(double i=0;i<count;i++){tick(step);time+=step;}
  remainder=duration-count*step;
 }
};
}
