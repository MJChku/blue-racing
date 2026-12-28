#pragma once
#include <utility>
#include "motion.hpp"
#include <array>
namespace phys {
// Sylvester's criterion for a symmetric inertia tensor. The same determinant is inverted by Body.
inline bool positive_inertia(M m){
 double d=dot(m.x,cross(m.y,m.z));
 return m.x.x>0 && m.x.x*m.y.y-m.x.y*m.x.y>0 && d>0 && std::isfinite(d);
}
// Infinitesimal twist from six prescribed scalar velocities at given offsets.
struct Covector {V linear,angular;};
inline bool twist(const Covector (&rows)[6],const double (&rates)[6],V& v,V& w){
 double a[6][7];
 for(int i=0;i<6;i++){
  auto r=rows[i];double row[]={r.linear.x,r.linear.y,r.linear.z,r.angular.x,r.angular.y,r.angular.z,rates[i]};
  std::copy(row,row+7,a[i]);}
 for(int i=0;i<6;i++){
  int p=i;for(int j=i+1;j<6;j++)if(std::abs(a[j][i])>std::abs(a[p][i]))p=j;
  if(std::abs(a[p][i])<1e-10)return false;
  for(int j=i;j<7;j++)std::swap(a[p][j],a[i][j]);
  double d=a[i][i];for(int k=i;k<7;k++)a[i][k]/=d;
  for(int j=0;j<6;j++)if(j!=i){double f=a[j][i];for(int k=i;k<7;k++)a[j][k]-=f*a[i][k];}
 }
 v={a[0][6],a[1][6],a[2][6]};w={a[3][6],a[4][6],a[5][6]};return true;
}
// Position a rigid platform at the intersection of five spheres and a height plane.
inline bool fit_platform(const V (&fixed)[5],const V (&local)[5],const double (&length)[5],V& origin,Q& q,double height,unsigned held=31){
 auto residual=[&](V p,Q orientation,double (&err)[6],Covector (&rows)[6]){
  M R=basis(orientation);double worst=0;
  for(int j=0;j<5;j++){
   if(!(held&(1u<<j))){err[j]=0;rows[j]={};continue;}
   V arm=R*local[j],d=p+arm-fixed[j];double actual=norm(d);
   if(actual<1e-12)return 1e20;
   V n=d/actual;rows[j]={n,cross(arm,n)};err[j]=length[j]-actual;worst=std::max(worst,std::abs(err[j]));}
  rows[5]={{0,1,0},{}};err[5]=height-p.y;return std::max(worst,std::abs(err[5]));};
 for(int iter=0;iter<48;iter++){
  Covector rows[6];double err[6];double old=residual(origin,q,err,rows);
  if(old<1e-9)return true;
  if(held!=31){
   // Minimum-motion step for fewer than six constraints. A small diagonal
   // regularizes the free directions; convergence still uses the actual gaps.
   Covector normal[6]{};double rhs[6]{};
   for(int i=0;i<6;i++){
    auto r=rows[i];double j[]={r.linear.x,r.linear.y,r.linear.z,r.angular.x,r.angular.y,r.angular.z};
    for(int k=0;k<6;k++){
     normal[k].linear+=r.linear*j[k];normal[k].angular+=r.angular*j[k];rhs[k]+=j[k]*err[i];}
   }
   constexpr V diagonal[]={{1e-7,0,0},{0,1e-7,0},{0,0,1e-7}};
   for(int k=0;k<6;k++){(k<3?normal[k].linear:normal[k].angular)+=diagonal[k%3];
    rows[k]=normal[k];err[k]=rhs[k];}
  }
  V v,w;if(!twist(rows,err,v,w))return false;
  bool improved=false;
  for(double step=1;step>.0005;step*=.5){V next=origin+v*step;Q next_q=rotation(w,step*norm(w))*q;
   if(residual(next,next_q,err,rows)<old){origin=next;q=next_q;improved=true;break;}}
  if(!improved)return false;
 }
 return false;
}
// Support of a circular rim clipped to a horizontal band; axis and direction are unit vectors.
inline bool rim_support(V centre,V axis,double radius,V direction,double low,double high,V& point){
 V vertical=V{0,1,0}-axis*axis.y;double span=norm(vertical);
 V projected=direction-axis*dot(direction,axis);
 V offset=unit(projected)*radius;point=centre+offset;
 if(point.y>=low && point.y<=high)return true;
 if(span<1e-10)return false;
 double z=(std::clamp(point.y,low,high)-centre.y)/span;
 if(std::abs(z)>radius)return false;
 V up=vertical/span,side=cross(axis,up);
 point=centre+up*z+side*std::copysign(std::sqrt(std::max(0.,radius*radius-z*z)),dot(direction,side));return true;
}
// A disc swept by a ball gives a rounded cylinder with continuous shoulder normals.
struct RoundedDisc {V centre,axis;double radius,edge;};
struct Touch {V point,normal;double depth;};
inline V project_disc(const RoundedDisc& s,V point){
 V d=point-s.centre;d=d-s.axis*dot(d,s.axis);double r=s.radius-s.edge,q=dot(d,d);
 return s.centre+(q>r*r?d*(r/std::sqrt(q)):d);
}
// Find the nearest stationary pair on a circular boundary. Projection onto
// the other convex feature gives the separation and its tangential derivative.
template<class Sample> inline void nearest_on_circle(Sample sample){
 constexpr int sectors=16;double step=2*pi/sectors,best=1e100,angle=0;
 for(int i=0;i<sectors;i++){auto r=sample(i*step);
  if(r.first<best){best=r.first;angle=i*step;}}
 double lo=angle-step,hi=angle+step;
 for(int i=0;i<31;i++){double mid=.5*(lo+hi);if(sample(mid).second<0)lo=mid;else hi=mid;}
 sample(.5*(lo+hi));
}
inline bool disctouch(const RoundedDisc& a,const RoundedDisc& b,Touch& t){
 V delta=a.centre-b.centre;double range=a.radius+b.radius;
 if(dot(delta,delta)>=range*range)return false;
 double ra=a.radius-a.edge,rb=b.radius-b.edge;
 V line=cross(a.axis,b.axis);double sin2=dot(line,line);
 V x{},y{};
 if(sin2<1e-16){
  V along=-delta+a.axis*dot(delta,a.axis);double d=norm(along);V u=d>1e-12?along/d:V{};
  double lo=std::max(-ra,d-rb),hi=std::min(ra,d+rb);
  x=a.centre+u*(lo<=hi?.5*(lo+hi):ra);y=project_disc(b,x);
 }else{
  // If a cap contains the projection of the opposite rim support, the
  // common normal is known exactly. This includes very small axis angles.
  auto interior=[](const RoundedDisc& face,const RoundedDisc& rim,V& p,V& q){
   double d=dot(rim.centre-face.centre,face.axis),r=rim.radius-rim.edge;
   V tangent=face.axis-rim.axis*dot(face.axis,rim.axis);double slope=norm(tangent);
   if(std::abs(d)<r*slope)return false;
   q=rim.centre-tangent*(std::copysign(r,d)/slope);
   p=q-face.axis*dot(q-face.centre,face.axis);
   return dot(p-face.centre,p-face.centre)<=std::pow(face.radius-face.edge,2);
  };
  if(!interior(a,b,x,y) && !interior(b,a,y,x)){
   // Intersecting medial planes share a line. For disjoint discs with
   // both closest points on their rims, minimize distance on one circle.
   V u=line/std::sqrt(sin2),v=unit(cross(a.axis,u));
   V o=a.centre+v*(dot(b.centre-a.centre,b.axis)/dot(v,b.axis));
   double ta=dot(a.centre-o,u),tb=dot(b.centre-o,u);
   double ha=ra*ra-dot(o+u*ta-a.centre,o+u*ta-a.centre);
   double hb=rb*rb-dot(o+u*tb-b.centre,o+u*tb-b.centre);
   bool common=false;
   if(ha>=0 && hb>=0){
    double lo=std::max(ta-std::sqrt(ha),tb-std::sqrt(hb)),hi=std::min(ta+std::sqrt(ha),tb+std::sqrt(hb));
    if(lo<=hi){x=y=o+u*(.5*(lo+hi));common=true;}
   }
   if(!common){
    // The derivative is the separation dotted into the circle tangent.
    // Select the nearest basin, then bracket its stationary normal.
    nearest_on_circle([&](double angle){
     double co=std::cos(angle),si=std::sin(angle);
     x=a.centre+(u*co+v*si)*ra;y=project_disc(b,x);
     return std::make_pair(dot(x-y,x-y),dot(x-y,v*co-u*si));
    });
   }
  }
 }
 V gap=x-y;double d=norm(gap);t.depth=a.edge+b.edge-d;
 if(t.depth<=0)return false;
 t.normal=d>1e-8?gap/d:unit(delta);
 if(dot(t.normal,t.normal)<.5)t.normal=a.axis;
 if(d>1e-8)t.point=(x+y+t.normal*(b.edge-a.edge))*.5;
 else{
  // Intersecting medial discs have no unique nearest normal. Use the
  // line through both centres, so pure axial spin still does no normal work.
  t.point=a.centre+t.normal*dot(x-a.centre,t.normal);
 }
 return true;
}
// Deepest contact of an axially symmetric solid against a finite-height
// half space. A lip supports the circular profile along its surface normal.
struct StripTouch {V point,normal;double gap;};
inline StripTouch strip_touch(V centre,V axis,double radius,double width,V base,V inward,
                              double low,double high){
 auto support=[&](V n,V& p){
  double axial=dot(n,axis);V proj=n-axis*axial;
  p=centre-axis*(axial==0?0:std::copysign(width,axial))-unit(proj)*radius;
 };
 V p;support(inward,p);
 if(p.y>=low && p.y<=high)return {p,inward,dot(p-base,inward)};
 double lip=p.y<low?low:high,sign=p.y<low?-1.:1.;
 V edge=base;edge.y=lip;
 // The support height changes monotonically with the tilt of its normal.
 // Halve the quarter circle 16 times; the angle found so far is kept as its cosine and sine and turned by each half.
 struct Turn {double c,s;};
 static const auto half=[](){std::array<Turn,16> t{};for(int k=0;k<16;k++){const double f=.5*pi/double(2<<k);t[k]={std::cos(f),std::sin(f)};}return t;}();
 double c=1,s=0;V n=inward;
 for(int k=0;k<16;k++){
  const double cf=c*half[k].c-s*half[k].s,sf=s*half[k].c+c*half[k].s;n=inward*cf+V{0,sign*sf,0};support(n,p);
  const V tangent=V{0,sign*cf,0}-inward*sf;
  if(dot(p-edge,tangent)>0)c=cf,s=sf;
 }
 // The support can fall on a whole generator at an axial or radial tie.
 double d=dot(p-edge,n);p=edge+n*d+(p-edge-inward*dot(p-edge,inward)-V{0,p.y-edge.y,0});
 return {p,n,d};
}
// Pressure centroid of a circular lip on a finite plane band. Equal arc elements
// exert unilateral force proportional to indentation. The exact support handles first touch.
inline V lip_centroid(V centre,V axis,double radius,double half_width,V normal,V tip,
                      double indentation,double bottom,double top){
 V side=unit(cross(axis,V{0,1,0}));if(dot(side,side)<.5)side=unit(cross(axis,V{0,0,1}));
 V up=cross(side,axis);
 V face=centre-axis*std::copysign(half_width,dot(axis,normal));
 static const auto circle=[](){std::array<V,32> arc{};
  for(int j=0;j<32;j++){double a=2*pi*j/32;arc[j]={std::cos(a),std::sin(a),0};}return arc;}();
 V sum{};double weight=0;
 for(auto u:circle){
  V d=face-tip+(side*u.x+up*u.y)*radius;
  double y=tip.y+d.y,w=indentation-dot(d,normal);
  if(w>0 && y>=bottom && y<=top){sum+=d*w;weight+=w;}
 }
 return weight>0?tip+sum/weight:tip;
}
struct Box {V centre,half;};
// A circular cord with a round section against a finite rectangle. All
// coordinates are in the rectangle frame, with the incident side at +x.
inline bool ring_plate(V centre,V axis,double major,double section,double height,double length,Touch& hit){
 if(centre.x<0 || centre.x>section+major*std::sqrt(std::max(0.,1-axis.x*axis.x)) ||
    std::abs(centre.z)>length+major+section || std::abs(centre.y)>height+major+section)return false;
 V radial=V{1,0,0}-axis*axis.x;double tilt=norm(radial);
 V u=tilt>1e-9?radial/tilt:unit(cross(axis,{0,0,1})),v=cross(axis,u);
 auto plate=[&](V p){return V{0,std::clamp(p.y,-height,height),std::clamp(p.z,-length,length)};};
 // When both faces are parallel, all the exposed arc touches at once.
 // Its pressure centroid can lie inside the central opening.
 if(tilt<1e-9 && centre.x<section){
  static const auto circle=[](){std::array<V,32> seq{};
   for(int i=0;i<32;i++)seq[i]={std::cos(2*pi*i/32),std::sin(2*pi*i/32),0};
   return seq;}();
  V sum{};int count=0;
  for(V a:circle){V point=centre+(u*a.x+v*a.y)*major;
   if(std::abs(point.y)<=height && std::abs(point.z)<=length){sum+=point;++count;}}
  if(count){hit.normal={1,0,0};hit.depth=section-centre.x;
   hit.point=sum/double(count);hit.point.x=-.5*hit.depth;return true;}
 }
 V p=centre-u*major,q=plate(p);
 if(p.y==q.y && p.z==q.z){
  // The far side of a pressed section stays on the incident side.
  if(p.x>=section)return false;
  hit.normal={1,0,0};hit.depth=section-p.x;
  hit.point=(p-hit.normal*section+q)*.5;return true;
 }
 // At a finite edge, find the common normal. Its moment about the
 // symmetry axis is zero, even at arbitrarily high angular velocity.
 nearest_on_circle([&](double angle){
  double co=std::cos(angle),si=std::sin(angle);
  p=centre+(u*co+v*si)*major;q=plate(p);
  return std::make_pair(dot(p-q,p-q),dot(p-q,v*co-u*si));
 });
 V delta=p-q;double d=norm(delta);
 if(d>=section || delta.x<0)return false;
 hit.normal=d>1e-9?delta/d:V{1,0,0};hit.depth=section-d;
 hit.point=(p-hit.normal*section+q)*.5;return true;
}
// Finite cylinder against an orthogonal housing. Principal separating planes
// bound penetration continuously at the ends as well as along the flanks.
inline bool cylinder_box(const RoundedDisc& disc,Box box,const Body& frame,Touch& hit){
 V d=disc.centre-frame.point(box.centre),cap=disc.axis;double depth=1e30;V normal;
 auto plane=[&](V n){
  double axial=dot(cap,n),radius=std::abs(axial)*disc.edge+disc.radius*std::sqrt(std::max(0.,1-axial*axial));
  V v=transpose(frame.R)*n;
  double gap=dot(d,n),over=radius+std::abs(v.x)*box.half.x+std::abs(v.y)*box.half.y+std::abs(v.z)*box.half.z-std::abs(gap);
  if(over<=0)return false;
  if(over<depth){depth=over;normal=n*std::copysign(1.,gap);}return true;
 };
 for(V n:{frame.R.x,frame.R.y,frame.R.z,cap})if(!plane(n))return false;
 for(V edge:{frame.R.x,frame.R.y,frame.R.z}){
  V n=cross(cap,edge);double len=norm(n);if(len>1e-6 && !plane(n/len))return false;}
 double axial=dot(cap,normal);V tip=disc.centre-cap*std::copysign(disc.edge,axial)-unit(normal-cap*axial)*disc.radius;
 V point=lip_centroid(disc.centre,cap,disc.radius,disc.edge,normal,tip,depth,-1e30,1e30);
 hit={point,normal,depth};return true;
}
inline V support(Box b,const Body& body,V direction){
 V n=transpose(body.R)*direction;
 return body.point(b.centre+V{std::copysign(b.half.x,n.x),std::copysign(b.half.y,n.y),std::copysign(b.half.z,n.z)});
}
// Separating axis theorem for oriented rectangular solids.
inline bool overlap(Box a,const Body& A,Box b,const Body& B,V& normal,double& depth){
 V delta=A.point(a.centre)-B.point(b.centre);depth=1e30;
 V axes[]={A.R.x,A.R.y,A.R.z,B.R.x,B.R.y,B.R.z};const M toA=transpose(A.R),toB=transpose(B.R);
 auto axis=[&](V n){
  double l=norm(n);if(l<1e-8)return true;n=n/l;
  auto radius=[&](const M& turn,V half){V u=turn*n;
   return std::abs(u.x)*half.x+std::abs(u.y)*half.y+std::abs(u.z)*half.z;};
  double d=dot(delta,n),pen=radius(toA,a.half)+radius(toB,b.half)-std::abs(d);
  if(pen<0)return false;
  if(pen<depth){depth=pen;normal=n*std::copysign(1.,d);}return true;};
 for(auto n:axes)if(!axis(n))return false;
 for(int i=0;i<3;i++)for(int j=3;j<6;j++)if(!axis(cross(axes[i],axes[j])))return false;
 return true;
}
inline V support_face(Box box,const Body& b,V dir,V target){
 V point=transpose(b.R)*(target-b.p)-box.centre,n=transpose(b.R)*dir;
 auto coord=[](double n,double p,double h){return std::abs(n)>1e-6?std::copysign(h,n):std::clamp(p,-h,h);};
 return b.point(box.centre+V{coord(n.x,point.x,box.half.x),coord(n.y,point.y,box.half.y),coord(n.z,point.z,box.half.z)});
}
// Project the opposing face onto the reference face. Integrate its clipped area in
// each quadrant (bits 0,1,2 denote negative x, negative z, positive y).
struct Footprint { double area[8]{},coverage=0; };
inline Footprint footprint(Box a,const Body& A,Box b,const Body& B,V out,int face){
 V axes[]={B.R.x,B.R.y,B.R.z};double ext[]={b.half.x,b.half.y,b.half.z};
 int k=0;for(int j=1;j<3;j++)if(std::abs(dot(axes[j],out))>std::abs(dot(axes[k],out)))k=j;
 int u=(k+1)%3,v=(k+2)%3;
 V mid=transpose(A.R)*(B.point(b.centre)-A.point(a.centre)-
                       axes[k]*std::copysign(ext[k],dot(axes[k],out)));
 V du=transpose(A.R)*axes[u]*ext[u],dv=transpose(A.R)*axes[v]*ext[v];
 struct P {double x,y;};
 auto project=[face](V p){return face<2?P{p.z,p.y}:face<4?P{p.x,p.z}:P{p.x,p.y};};
 P half=project(a.half);V corners[]={mid-du-dv,mid+du-dv,mid+du+dv,mid-du+dv};
 Footprint f;double total=0;
 for(int quadrant=0;quadrant<4;quadrant++){
  double sx=(quadrant&1)?-1.:1.,sy=(quadrant&2)?-1.:1.;
  P pts[12],tmp[12];int count=4;
  for(int j=0;j<4;j++){auto p=project(corners[j]);pts[j]={sx*p.x,sy*p.y};}
  auto cut=[&](double nx,double ny,double d){int n=0;
   for(int i=0;i<count;i++){auto x=pts[i],y=pts[(i+1)%count];double a=x.x*nx+x.y*ny-d,b=y.x*nx+y.y*ny-d;
    if(a<=0)tmp[n++]=x;
    if((a<0 && b>0)||(a>0 && b<0)){double t=a/(a-b);tmp[n++]={x.x+t*(y.x-x.x),x.y+t*(y.y-x.y)};}}
   std::copy(tmp,tmp+n,pts);count=n;};
  cut(-1,0,0);cut(0,-1,0);cut(1,0,half.x);cut(0,1,half.y);
  double area=0;for(int i=1;i+1<count;i++)area+=std::abs((pts[i].x-pts[0].x)*(pts[i+1].y-pts[0].y)-
                                                        (pts[i].y-pts[0].y)*(pts[i+1].x-pts[0].x));
  int zone=face<2?(face==1)+2*(sx<0)+4*(sy>0):face<4?(sx<0)+2*(sy<0)+4*(face==2):
                                                      (sx<0)+2*(face==5)+4*(sy>0);
  f.area[zone]=area;total+=area;
 }
 if(total>0){for(auto& x:f.area)x/=total;f.coverage=std::min(1.,total/(8*half.x*half.y));}
 return f;
}
// Clip the incident rectangle to the reference prism. Pressure rises with local indentation.
// Integrating over the clipped patch avoids jumps from one edge to the other for nearly parallel faces.
inline V face_contact(Box a,const Body& A,Box b,const Body& B,V n){
 struct Face {V centre,u,v,out;double w,h,alignment;};
 auto face=[](Box box,const Body& body,V dir){
  V axes[]={body.R.x,body.R.y,body.R.z};double half[]={box.half.x,box.half.y,box.half.z};
  int k=0;for(int j=1;j<3;j++)if(std::abs(dot(axes[j],dir))>std::abs(dot(axes[k],dir)))k=j;
  int u=(k+1)%3,v=(k+2)%3;V normal=axes[k]*std::copysign(1.,dot(axes[k],dir));
  return Face{body.point(box.centre)+normal*half[k],axes[u],axes[v],normal,half[u],half[v],dot(normal,dir)};
 };
 Face r=face(a,A,-n),i=face(b,B,n);
 if(i.alignment>r.alignment+1e-10)std::swap(r,i);
 V mid=(A.point(a.centre)+B.point(b.centre))*.5;
 auto fallback=[&](){return (support_face(a,A,-n,mid)+support_face(b,B,n,mid))*.5;};
 if(r.alignment<.98)return fallback();
 V u=i.u*i.w,v=i.v*i.h,o=i.centre-r.centre;
 V pts[12]={o-u-v,o+u-v,o+u+v,o-u+v},tmp[12];int count=4;
 auto clip=[&](V normal,double plane){
  int m=0;
  for(int j=0;j<count;j++){
   V x=pts[j],y=pts[(j+1)%count];double dx=dot(normal,x)-plane,dy=dot(normal,y)-plane;
   if(dx<=0)tmp[m++]=x;
   if((dx<0 && dy>0)||(dx>0 && dy<0))tmp[m++]=x+(y-x)*(dx/(dx-dy));}
  std::copy(tmp,tmp+m,pts);count=m;};
 clip(r.u,r.w);clip(-r.u,r.w);clip(r.v,r.h);clip(-r.v,r.h);clip(r.out,0);
 V moment{};double mass=0;
 for(int j=1;j+1<count;j++){
  V x=pts[0],y=pts[j],z=pts[j+1];double area=std::abs(dot(r.out,cross(y-x,z-x)));
  double dx=-dot(r.out,x),dy=-dot(r.out,y),dz=-dot(r.out,z),sum=dx+dy+dz;
  mass+=area*sum;moment+=((x+y+z)*sum+x*dx+y*dy+z*dz)*(area*.25);}
 if(mass<1e-14)return fallback();
 V centre=moment/mass;return r.centre+centre-r.out*(.5*dot(centre,r.out));
}

// Support deficit of a circular section cut by a chord of depth d, viewed at angle a.
struct ChordContact {double deficit,tangent;};
inline ChordContact chord_contact(double radius,double depth,double angle){
 if(depth<=0 || radius<=0)return {};
 depth=std::min(radius,depth);double c=std::cos(angle);
 if(c<=1-depth/radius)return {};
 double s=std::sin(angle),edge=std::sqrt(depth*(2*radius-depth));
 return {radius-(radius-depth)*c-edge*std::abs(s),
         s==0?0.:-(radius-depth)*s+std::copysign(edge,s)*c};
}
inline double chord_deficit(double radius,double depth,double angle){return chord_contact(radius,depth,angle).deficit;}
}
