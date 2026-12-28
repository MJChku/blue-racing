#pragma once
#include <algorithm>
#include <cmath>
#include <cstddef>

namespace phys {
constexpr double pi=3.14159265358979323846;
// The fourth number means nothing. It fills a register, and it is there in every build, so that files with vectors in them can be read by all of them.
struct V { double x=0,y=0,z=0,none=0; };
#if defined(__AVX2__) && defined(__clang__)
// Four lanes in one register. Every sum keeps the order of the plain form below, so both give the same bits.
typedef double Lanes __attribute__((vector_size(32)));
inline Lanes lanes(const V& a){Lanes l;__builtin_memcpy(&l,&a,32);return l;}
inline V packed(Lanes l){V a;__builtin_memcpy(&a,&l,32);return a;}
inline Lanes spread(double b){return Lanes{b,b,b,b};}
inline V operator+(V a,V b){return packed(lanes(a)+lanes(b));}
inline V operator-(V a,V b){return packed(lanes(a)-lanes(b));}
inline V operator-(V a){return packed(-lanes(a));}
inline V operator*(V a,double b){return packed(lanes(a)*spread(b));}
inline V operator/(V a,double b){return a*(1/b);}
inline V& operator+=(V& a,V b){return a=a+b;}
inline double dot(V a,V b){const Lanes p=lanes(a)*lanes(b);return p[0]+p[1]+p[2];}
inline V cross(V a,V b){const Lanes l=lanes(a),r=lanes(b);
 return packed(__builtin_shufflevector(l,l,1,2,0,3)*__builtin_shufflevector(r,r,2,0,1,3)-__builtin_shufflevector(l,l,2,0,1,3)*__builtin_shufflevector(r,r,1,2,0,3));}
#else
inline V operator+(V a,V b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline V operator-(V a,V b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline V operator-(V a){return {-a.x,-a.y,-a.z};}
inline V operator*(V a,double b){return {a.x*b,a.y*b,a.z*b};}
inline V operator/(V a,double b){return a*(1/b);}
inline V& operator+=(V& a,V b){return a=a+b;}
inline double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
#endif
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
#if defined(__AVX2__) && defined(__clang__)
 return packed(lanes(m.x)*spread(a.x)+lanes(m.y)*spread(a.y)+lanes(m.z)*spread(a.z));
#else
 return {m.x.x*a.x+m.y.x*a.y+m.z.x*a.z,
         m.x.y*a.x+m.y.y*a.y+m.z.y*a.z,
         m.x.z*a.x+m.y.z*a.y+m.z.z*a.z};
#endif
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
 // Worked out on the side and stored whole: what is read again at once does not wait for its three numbers to arrive in memory.
 M update_inverse(){
  const M left=principal?M{R.x*inv_local.x.x,R.y*inv_local.y.y,R.z*inv_local.z.z}:R*inv_local;
  // Inertia is symmetric. Form the six independent components of R I⁻¹ Rᵀ.
  const V x=left*V{R.x.x,R.y.x,R.z.x};
  const double yy=left.x.y*R.x.y+left.y.y*R.y.y+left.z.y*R.z.y;
  const double zy=left.x.z*R.x.y+left.y.z*R.y.y+left.z.z*R.z.y;
  const double zz=left.x.z*R.x.z+left.y.z*R.y.z+left.z.z*R.z.z;
  const M all={x,{x.y,yy,zy},{x.z,zy,zz}};inv_world=all;return all;
 }
 void sync(){const M turned=basis(q);R=turned;w=update_inverse()*L;}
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
  const M turned=basis(q);R=turned;axis=turned*local_axis;const V own=total-axis*momentum;L=own;w=update_inverse()*own;return axis;
 }
 double kinetic()const{return .5*(mass*dot(v,v)+dot(L,w));}
};
// Four bodies at once, each with a spinning part on an axis of its own: the same sums as advance_axial, side by side.
inline void advance_axial(Body* const (&b)[4],double h,const V (&local)[4],const double (&momentum)[4],V (&axis)[4]){
#if defined(__AVX2__) && defined(__clang__)
 struct T {Lanes x,y,z;};struct N {T x,y,z;};
 auto turn=[](Lanes a,Lanes b,Lanes c,Lanes d,Lanes& x,Lanes& y,Lanes& z,Lanes& w){          // rows into columns
  const Lanes p=__builtin_shufflevector(a,b,0,4,2,6),q=__builtin_shufflevector(a,b,1,5,3,7),r=__builtin_shufflevector(c,d,0,4,2,6),s=__builtin_shufflevector(c,d,1,5,3,7);
  x=__builtin_shufflevector(p,r,0,1,4,5);z=__builtin_shufflevector(p,r,2,3,6,7);y=__builtin_shufflevector(q,s,0,1,4,5);w=__builtin_shufflevector(q,s,2,3,6,7);};
 auto read=[&](auto of){T t;Lanes w;turn(lanes(of(0)),lanes(of(1)),lanes(of(2)),lanes(of(3)),t.x,t.y,t.z,w);return t;};
 auto write=[&](const T& t,auto to){Lanes r[4];turn(t.x,t.y,t.z,Lanes{},r[0],r[1],r[2],r[3]);for(int i=0;i<4;i++)to(i)=packed(r[i]);};
 auto matrix=[&](auto of){return N{read([&](int i){return of(i).x;}),read([&](int i){return of(i).y;}),read([&](int i){return of(i).z;})};};
 auto scaled=[](const T& a,Lanes f){return T{a.x*f,a.y*f,a.z*f};};auto plus=[](const T& a,const T& c){return T{a.x+c.x,a.y+c.y,a.z+c.z};};auto minus=[](const T& a,const T& c){return T{a.x-c.x,a.y-c.y,a.z-c.z};};
 auto across=[](const T& a,const T& c){return T{a.y*c.z-a.z*c.y,a.z*c.x-a.x*c.z,a.x*c.y-a.y*c.x};};
 auto times=[](const N& m,const T& a){return T{m.x.x*a.x+m.y.x*a.y+m.z.x*a.z,m.x.y*a.x+m.y.y*a.y+m.z.y*a.z,m.x.z*a.x+m.y.z*a.y+m.z.z*a.z};};
 const Lanes spin{momentum[0],momentum[1],momentum[2],momentum[3]};const T own_axis=read([&](int i){return local[i];});
 const T total=plus(read([&](int i){return b[i]->L;}),scaled(times(matrix([&](int i)->const M&{return b[i]->R;}),own_axis),spin));
 const T was=read([&](int i){return b[i]->w;}),mid=plus(was,scaled(times(matrix([&](int i)->const M&{return b[i]->inv_world;}),across(total,was)),spread(.5*h)));
 write(plus(read([&](int i){return b[i]->p;}),scaled(read([&](int i){return b[i]->v;}),spread(h))),[&](int i)->V&{return b[i]->p;});
 const auto four=[&](int i){Lanes l;__builtin_memcpy(&l,&b[i]->q,32);return l;};Lanes w,x,y,z;turn(four(0),four(1),four(2),four(3),w,x,y,z);
 const Lanes H=spread(h),half=spread(.5),one=spread(1),two=spread(2),dx=mid.x*H*half,dy=mid.y*H*half,dz=mid.z*H*half;
 Lanes qw=one*w-dx*x-dy*y-dz*z,qx=one*x+dx*w+dy*z-dz*y,qy=one*y+dy*w+dz*x-dx*z,qz=one*z+dz*w+dx*y-dy*x;
 const Lanes square=qw*qw+qx*qx+qy*qy+qz*qz,d=square-one,root=__builtin_elementwise_sqrt(square),exact=one/root,near=one+d*(spread(-.5)+d*(spread(.375)-spread(.3125)*d));
 const auto small=(d<spread(1e-4)) & (-d<spread(1e-4));const Lanes n=(Lanes)(((decltype(small))near & small)|((decltype(small))exact & ~small));
 qw*=n;qx*=n;qy*=n;qz*=n;Lanes r[4];turn(qw,qx,qy,qz,r[0],r[1],r[2],r[3]);
 const N R{{one-two*(qy*qy+qz*qz),two*(qx*qy+qw*qz),two*(qx*qz-qw*qy)},{two*(qx*qy-qw*qz),one-two*(qx*qx+qz*qz),two*(qy*qz+qw*qx)},{two*(qx*qz+qw*qy),two*(qy*qz-qw*qx),one-two*(qx*qx+qy*qy)}};
 const T now=times(R,own_axis),L=minus(total,scaled(now,spin));const N inner=matrix([&](int i)->const M&{return b[i]->inv_local;});
 const N left{times(R,inner.x),times(R,inner.y),times(R,inner.z)};const T first=times(left,{R.x.x,R.y.x,R.z.x});
 const Lanes yy=left.x.y*R.x.y+left.y.y*R.y.y+left.z.y*R.z.y,zy=left.x.z*R.x.y+left.y.z*R.y.y+left.z.z*R.z.y,zz=left.x.z*R.x.z+left.y.z*R.y.z+left.z.z*R.z.z;
 const N all{first,{first.y,yy,zy},{first.z,zy,zz}};
 for(int i=0;i<4;i++)__builtin_memcpy(&b[i]->q,&r[i],32);
 write(R.x,[&](int i)->V&{return b[i]->R.x;});write(R.y,[&](int i)->V&{return b[i]->R.y;});write(R.z,[&](int i)->V&{return b[i]->R.z;});
 write(all.x,[&](int i)->V&{return b[i]->inv_world.x;});write(all.y,[&](int i)->V&{return b[i]->inv_world.y;});write(all.z,[&](int i)->V&{return b[i]->inv_world.z;});
 write(L,[&](int i)->V&{return b[i]->L;});write(times(all,L),[&](int i)->V&{return b[i]->w;});write(now,[&](int i)->V&{return axis[i];});
#else
 for(int i=0;i<4;i++)axis[i]=b[i]->advance_axial(h,local[i],momentum[i]);
#endif
}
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
