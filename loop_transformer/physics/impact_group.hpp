#pragma once
#include <utility>
#include "elements.hpp"
#include <array>
namespace phys {
// Condense the common impulse mode of an attached assembly for short impacts.
// Relative motion survives. Equal rigid velocity increments preserve the summed impulse and moment.
struct ImpactGroup {
 std::array<Body*,12> members{};int count=0;Body combined;V initial_v,initial_w;
 void add(Body& b){if(b.im)members[count++]=&b;}
 void collect(){
  MassProperties prop;V ref=members[0]->p,linear{};
  for(int i=0;i<count;i++){auto& b=*members[i];prop.add(b.mass,b.p-ref,inverse(b.inv_world));linear+=b.v*b.mass;}
  combined.p=ref+prop.centre();combined.v=linear/prop.mass;combined.set_mass(prop.mass,prop.central());
  for(int i=0;i<count;i++){auto& b=*members[i];combined.L+=b.L+cross(b.p-combined.p,b.v*b.mass);}
  combined.sync();initial_v=combined.v;initial_w=combined.w;
 }
 void distribute(){
  V dv=combined.v-initial_v,dw=combined.w-initial_w;
  for(int i=0;i<count;i++){auto& b=*members[i];b.v+=dv+cross(dw,b.p-combined.p);
   b.impulse({},inverse(b.inv_world)*dw);}
 }
};
inline double crush_stroke(double work,double onset,double hardening){
 return 2*work/(onset+std::sqrt(onset*onset+2*hardening*work));}
inline double spring_energy(double rate,double extension){return .5*rate*extension*extension;}
inline double beam_compliance(double span,double location,double EI){
 double arm=location*(span-location);return arm*arm/(3*EI*span);}
// Deflection influence at x under a unit load at y on a simply supported span (m/N).
inline double beam_influence(double length,double x,double y,double EI){
 if(x>y)std::swap(x,y);
 double b=length-y;
 return x*b*(length*length-x*x-b*b)/(6*length*EI);
}
inline double simply_supported_modal_mass(double length,double line_mass){
 return .5*length*line_mass;  // integral of sin²(pi x/L)
}
inline double three_hinge_load(double length,double at,double Mp){
 double arms=at*(length-at);
 return arms>0?2*Mp*length/arms:1e100;
}
// Unloaded best-fit rigid plane on uniformly spaced elastic supports.
// The mean and first Fourier terms have zero resultant force and moment.
template<int N> inline V free_disc(const double (&set)[N],const std::array<V,N>& directions){
 V pose{};for(int j=0;j<N;j++){pose.x+=set[j];pose.y+=2*set[j]*directions[j].y;pose.z+=2*set[j]*directions[j].z;}
 return pose/N;
}
// Independent elastic supports at the ends of each simply supported span.
// Unit-load reactions interpolate to the displacement at the observation point.
inline double span_compliance(int difference,double length,double x,double y,double EI,double post){
 double u=x/length,v=y/length;
 if(difference==0)return beam_influence(length,x,y,EI)+((1-u)*(1-v)+u*v)/post;
 if(difference==1)return (1-u)*v/post;
 if(difference==-1)return u*(1-v)/post;
 return 0;
}
struct SheetSection {double second,plastic;};
// Uniform thin sheet traced in a plane. Bending about its centroidal
// vertical axis; the fully plastic neutral axis bisects developed area.
template<int N> inline SheetSection sheet_section(const V (&points)[N],double thickness){
 double ds[N-1],sum=0,first=0,lo=points[0].x,hi=lo;
 for(int i=0;i<N-1;i++){
  double a=points[i].x,b=points[i+1].x;ds[i]=norm(points[i+1]-points[i]);
  sum+=ds[i];first+=.5*(a+b)*ds[i];lo=std::min({lo,a,b});hi=std::max({hi,a,b});}
 for(int j=0;j<48;j++){
  double mid=(lo+hi)*.5,area=0;
  for(int i=0;i<N-1;i++){
   double a=std::min(points[i].x,points[i+1].x),b=std::max(points[i].x,points[i+1].x);
   area+=ds[i]*(b==a?double(mid>=a):std::clamp((mid-a)/(b-a),0.,1.));}
  if(2*area<sum)lo=mid;else hi=mid;
 }
 SheetSection r{};double cg=first/sum;
 for(int i=0;i<N-1;i++){
  double a=points[i].x-cg,b=points[i+1].x-cg,area=ds[i]*thickness;
  r.second+=area*(a*a+a*b+b*b)/3;
  a=points[i].x-lo;b=points[i+1].x-lo;
  r.plastic+=area*(a*b<0?(a*a+b*b)/(2*std::abs(b-a)):.5*std::abs(a+b));}
 return r;
}
// Monotone compression envelope: cellular material, progressive folding, dense backing.
struct CrushLaw {
 double initial,transition,rise,stroke,backing,unload,onset=0;
 // Parallel columns shorten equally; force, stiffness and work add across their area.
 CrushLaw portion(double a)const{return {initial*a,transition,rise*a,stroke,backing*a,unload*a,onset*a};}
 double tangent(double set,double prior)const{
  if(set<=prior)return unload;
  double plastic=set<transition?initial:(set<stroke?rise:backing);
  return 1/(1/unload+1/plastic);
 }
 double front()const{return onset+initial*transition;}
 double knee()const{return front()+rise*(stroke-transition);}
 double set_at(double force)const{
  if(force<=onset)return 0;
  if(force<front())return (force-onset)/initial;
  if(force<knee())return transition+(force-front())/rise;
  return stroke+(force-knee())/backing;
 }
 double compress_set(double depth,double prior,double k)const{
  if(depth*k<=onset)return prior;
  double fold=transition+front()/k,dense=stroke+knee()/k;
  double set=depth<fold?(depth-onset/k)/(1+initial/k):depth<dense?transition+(depth-fold)/(1+rise/k):
             stroke+(depth-dense)/(1+backing/k);
  return std::max(prior,set);
 }
 double work_at(double set)const{
  double a=std::min(set,transition),b=std::clamp(set-transition,0.,stroke-transition),c=std::max(0.,set-stroke);
  return a*(onset+.5*initial*a)+b*(front()+.5*rise*b)+c*(knee()+.5*backing*c);
 }
 double set_from_work(double energy)const{
  double w=work_at(transition);if(energy<=w)return onset>0?crush_stroke(energy,onset,initial):std::sqrt(2*energy/initial);
  if(energy<=work_at(stroke))return transition+crush_stroke(energy-w,front(),rise);
  return stroke+crush_stroke(energy-work_at(stroke),knee(),backing);
 }
};
struct CrushPair {double force,set_a,set_b,elastic_a,elastic_b;};
inline CrushPair compress_pair(double depth,const CrushLaw& a,double pa,const CrushLaw& b,double pb){
 double compliance=1/a.unload+1/b.unload,lo=0,hi=std::max(0.,depth-pa-pb)/compliance;
 // Series elements have the same normal force. Unloading preserves each permanent set.
 for(int i=0;i<32 && hi-lo>1e-5;i++){
  double f=(hi+lo)*.5,x=f*compliance+std::max(pa,a.set_at(f))+std::max(pb,b.set_at(f));
  if(x<depth)lo=f;else hi=f;
 }
 double f=(lo+hi)*.5;
 return {f,std::max(pa,a.set_at(f)),std::max(pb,b.set_at(f)),.5*f*f/a.unload,.5*f*f/b.unload};
}
// Parallel elastic layer and recessed yielding insert bearing on a yielding support.
struct BackedResponse {double soft,hard,set,base_set,elastic;};
inline BackedResponse backed_contact(double soft_depth,double hard_depth,double soft_k,
 const CrushLaw& insert,double prior,const CrushLaw& base,double base_prior){
 double lo=base_prior,hi=std::max({lo,soft_depth,hard_depth-prior});
 auto load=[&](double d){
  double x=std::max(0.,soft_depth-d),y=std::max(0.,hard_depth-d);
  double set=insert.compress_set(y,prior,insert.unload);
  double f=soft_k*x,g=insert.unload*std::max(0.,y-set);
  return BackedResponse{f,g,set,std::max(base_prior,base.set_at(f+g)),.5*(f*x+g*g/insert.unload)};
 };
 for(int i=0;i<32 && hi-lo>1e-10;i++){
  double d=(lo+hi)*.5;auto r=load(d);
  if((r.soft+r.hard)/base.unload+r.base_set>d)lo=d;else hi=d;
 }
 return load(.5*(lo+hi));
}
// Independent folds on a rotating annulus share an elastic web and foundation.
// Gaps and normals are frozen during one impulse. Balance normal force
// and both bending moments using the tangent of each engaged sector.
template<int N,int S> struct ArcResponse {
 double soft=0,hard=0,elastic=0,work=0,base_set=0,metal_rate=0;
 V centroid{};double set[N]{};std::array<double,S> support_set{};
};
template<int N,int S=0> inline ArcResponse<N,S> annular_contact(double depth,double soft_k,const CrushLaw& lip,
 const double (&gap)[N],const double (&prior)[N],const V (&point)[N],const V (&lever)[N],double web,const CrushLaw& base,double old,
 const CrushLaw* rib=nullptr,const double* retained=nullptr,const V* arms=nullptr,double tilt_compliance=0){
 ArcResponse<N,S> out{};
 // Foundation displacement, web displacement and two tilts times support
 // radius. Uniformly spaced axial supports give K_theta = K_z R^2/2.
 constexpr int D=S>0?6:4;double x[D]{old};const double tilt=.5*web;
 static_assert(N%4==0);double reach_y[N],reach_z[N];for(int i=0;i<N;i++){reach_y[i]=lever[i].y;reach_z[i]=lever[i].z;}
 auto evaluate=[&](const double* pose,double* g,double (*A)[D],bool save){
  double b=std::max(old,pose[0]),set=base.compress_set(b,old,base.unload);
  double reaction=base.unload*(b-set),soft=soft_k*std::max(0.,depth-b);
  g[0]=reaction-soft;g[1]=web*pose[1];g[2]=tilt*pose[2];g[3]=tilt*pose[3];
  if(A){A[0][0]=base.tangent(set,old)+(soft>0?soft_k:0);
   A[1][1]=web;A[2][2]=A[3][3]=tilt;}
  if(save){out.soft=soft;out.base_set=set;
   out.elastic=.5*(soft*soft/soft_k+pose[1]*pose[1]*web+tilt*(pose[2]*pose[2]+pose[3]*pose[3]));}
  if constexpr(S>0){
   g[1]=g[2]=g[3]=0;if(A)A[1][1]=A[2][2]=A[3][3]=0;
   if(save)out.elastic=.5*soft*soft/soft_k;
   // Two rotations of the inner support are in series with the ring of ribs.
   // Pose coordinates are edge travel. A rigid inner support leaves these rows uncoupled.
   double kbase=tilt_compliance>0?1/tilt_compliance:1;
   g[4]=kbase*pose[4];g[5]=kbase*pose[5];
   if(A)A[4][4]=A[5][5]=kbase;
   if(save)out.elastic+=.5*kbase*(pose[4]*pose[4]+pose[5]*pose[5]);
   for(int i=0;i<S;i++){
    double u=arms[i].y,v=arms[i].z,jac[]={1.,u,v,tilt_compliance>0?-u:0.,tilt_compliance>0?-v:0.};
    double gap=pose[1]+jac[1]*pose[2]+jac[2]*pose[3]+jac[3]*pose[4]+jac[4]*pose[5];
    double rest=rib->compress_set(gap,retained[i],rib->unload);
    double f=rib->unload*(gap-rest),k=rib->tangent(rest,retained[i]);
    for(int j=0;j<5;j++){g[j+1]+=f*jac[j];if(A)for(int l=0;l<=j;l++)A[j+1][l+1]+=k*jac[j]*jac[l];}
    if(save){out.support_set[i]=rest;out.work+=rib->work_at(rest)-rib->work_at(retained[i]);out.elastic+=.5*f*f/rib->unload;}
   }
  }
  // Few strips are pressed at a time: the way of all of them first, in plain arithmetic, then only the groups of four that have one.
  double way[N];const double p1=pose[1],p2=pose[2],p3=pose[3];
  for(int i=0;i<N;i++)way[i]=gap[i]-b-p1-reach_y[i]*p2-reach_z[i]*p3;
  if(save)for(int i=0;i<N;i++)out.set[i]=prior[i];
  for(int i=0;i<N;i++){
   if(i%4==0 && !((way[i]>prior[i])|(way[i+1]>prior[i+1])|(way[i+2]>prior[i+2])|(way[i+3]>prior[i+3]))){i+=3;continue;}
   const double u=reach_y[i],v=reach_z[i],d=way[i];
   if(d<=prior[i])continue;      // pressed less than it is folded: no load
   double next=lip.compress_set(d,prior[i],lip.unload);
   double f=lip.unload*std::max(0.,d-next);
   if(save)out.set[i]=next;
   if(f<=0)continue;
   g[0]-=f;g[1]-=f;g[2]-=f*u;g[3]-=f*v;
   double k=lip.tangent(next,prior[i]);
   if(A){double jac[]={1,1,u,v};
    for(int j=0;j<4;j++)for(int l=0;l<=j;l++)A[j][l]+=k*jac[j]*jac[l];}
   if(save){out.hard+=f;out.centroid+=point[i]*f;out.metal_rate+=k;
    out.elastic+=.5*f*f/lip.unload;out.work+=lip.work_at(next)-lip.work_at(prior[i]);}
  }
 };
 double g[D],A[D][D]{};evaluate(x,g,A,false);
 for(int it=0;it<24;it++){
  double dx[D],err=0;for(int j=0;j<D;j++){dx[j]=-g[j];err=std::max(err,std::abs(g[j]));}
  if(err<1e-5)break;
  for(int j=0;j<D;j++){
   for(int k=0;k<j;k++){
    for(int l=0;l<k;l++)A[j][k]-=A[j][l]*A[k][l]*A[l][l];
    A[j][k]/=A[k][k];dx[j]-=A[j][k]*dx[k];}
   for(int l=0;l<j;l++)A[j][j]-=A[j][l]*A[j][l]*A[l][l];}
  for(int j=D-1;j>=0;j--){dx[j]/=A[j][j];for(int k=j+1;k<D;k++)dx[j]-=A[k][j]*dx[k];}
  // Convex piecewise quadratic potential: its slope along the step rises piecewise in straight lines. When contact with a new strip changes the tangent
  // across the trial step, bracket the minimum with chords of the slope. The next Newton step makes up for what is left.
  double from[D],lo=0,hi=1,step=1,below=0,above=0;for(int j=0;j<D;j++){from[j]=x[j];below+=g[j]*dx[j];}
  const double enough=-(it<8?.02:1e-6)*below;
  for(int k=0;;k++){
   for(int j=0;j<D;j++){x[j]=from[j]+step*dx[j];for(int l=0;l<D;l++)A[j][l]=0;}
   evaluate(x,g,A,false);double slope=0;for(int j=0;j<D;j++)slope+=g[j]*dx[j];
   if((k==0 && slope<=0) || std::abs(slope)<=enough || k==24)break;
   if(slope>0){hi=step;above=slope;}else {lo=step;below=slope;}
   step=std::clamp(lo-below*(hi-lo)/(above-below),lo+.05*(hi-lo),hi-.05*(hi-lo));
  }
  // The base keeps its fold: below it nothing depends on x[0], and Newton would creep back over that plateau.
  x[0]=std::max(x[0],old);
 }
 for(auto& row:A)std::fill_n(row,D,0.);
 evaluate(x,g,A,true);
 if(out.hard>0){
  out.centroid=out.centroid/out.hard;
  // Condense the three web coordinates with the base fixed. This is
  // d(sum of strip forces)/d(uniform approach), including tilt and yield.
  for(int j=1;j<D;j++){
   for(int k=1;k<j;k++){
    for(int l=1;l<k;l++)A[j][k]-=A[j][l]*A[k][l]*A[l][l];
    A[j][k]/=A[k][k];A[j][0]-=A[j][k]*A[k][0];}
   for(int k=1;k<j;k++)A[j][j]-=A[j][k]*A[j][k]*A[k][k];
   out.metal_rate-=A[j][0]*A[j][0]/A[j][j];
  }
  out.metal_rate=std::max(0.,out.metal_rate);
 }
 return out;
}
// A newly reached feature has no preloaded compliance. Only the conjugate
// approach velocity can compress it; leaving an edge releases its stored load.
struct ContactStroke {
 double depth=0;
 double approach(double overlap,double closing,double h){
  depth=std::clamp(depth+h*closing,0.,std::max(0.,overlap));return depth;}
 void yield(double d){depth=std::max(0.,depth-d);}
};
// Foundation radiation impedance, smoothly engaged over the local fold scale.
inline double foundation_force(double spring,double closing,double impedance,double scale){
 return std::max(0.,spring+closing*impedance*spring/(spring+scale));
}
struct SupportResponse {double impulse,elastic,heat;};
// Backward Euler on a unilateral Kelvin–Voigt support. Positive velocity closes the gap.
inline SupportResponse compliant_support(double depth,double closing,double k,double c,double inv,double h){
 double j=std::max(0.,h*(k*depth+(c+h*k)*closing)/(1+h*(c+h*k)*inv));
 double v=closing-inv*j;
 return {j,spring_energy(k,std::max(0.,depth+h*v)),j>0?c*v*v*h:0};
}
// A prescribed impulse against a fixed surface. Midpoint work is exact for
// each sequential impulse on the instantaneous point mobility.
struct SurfaceWork {V impulse;double normal_work,heat,closing;};
inline SurfaceWork fixed_surface(AxialPoint a,V n,double j,double shear_limit){
 V before=a.velocity(),normal=n*j;a.push(normal);V v=a.velocity(),t=v-n*dot(v,n);
 double speed=norm(t),work=-dot(normal,(before+v)*.5);
 if(speed<1e-10)return {normal,work,0,-dot(before,n)};
 V d=t/speed;double inv=a.inverse_mass(d),f=std::min(shear_limit,speed/inv);
 a.push(d*(-f));return {normal-d*f,work,f*(speed-.5*f*inv),-dot(before,n)};
}
struct SlidingContact {SupportResponse support;double closing;V impulse;double yielded=0;};
// Implicit normal spring/dashpot followed by work-conjugate Coulomb friction.
inline SlidingContact support_pair(AxialPoint a,AxialPoint b,V n,double depth,double k,double damping,double mu,double h){
 V rel=a.velocity()-b.velocity();double closing=-dot(rel,n);
 auto force=compliant_support(depth,closing,k,damping,a.inverse_mass(n)+b.inverse_mass(n),h);
 if(force.impulse<=0)return {force,closing,{}};
 V total=n*force.impulse;a.push(total);b.push(-total);
 V v=a.velocity()-b.velocity(),t=v-n*dot(v,n);double speed=norm(t);
 if(speed>1e-10){
  V d=t/speed;double inv=a.inverse_mass(d)+b.inverse_mass(d);
  double j=std::min(mu*force.impulse,speed/inv);a.push(d*(-j));b.push(d*j);
  force.heat+=j*(speed-.5*j*inv);total+=d*(-j);
 }
 return {force,closing,total};
}
// A finite contact region stores its own recoverable strain energy. Material
// leaving its edge releases that energy locally, with no impulse on an absent body.
struct ContactRegion {
 double stored=0;
 double release(){double energy=stored;stored=0;return energy;}
 SlidingContact apply(AxialPoint a,AxialPoint b,V n,double gap,double k,double c,double mu,double h,double yield=1e100){
  double closing=-dot(a.velocity()-b.velocity(),n),inv=a.inverse_mass(n)+b.inverse_mass(n);
  double x=std::min(gap,std::sqrt(2*stored/k)),impedance=c+.5*h*k;
  double j=std::max(0.,h*(k*x+impedance*closing)/(1+.5*h*impedance*inv));
  bool flowing=j>yield*h;if(flowing)j=yield*h;
  double available=spring_energy(k,x);
  if(j*(closing-.5*j*inv)<-available)
   j=(closing+std::sqrt(closing*closing+2*inv*available))/inv;
  double mean=closing-.5*inv*j,work=j*mean;
  double next=std::min(std::max(0.,available+work),spring_energy(k,std::clamp(x+h*mean,0.,std::min(gap,yield/k))));
  double loss=std::max(0.,stored+work-next);
  double set=flowing && yield>0?std::min(loss/yield,std::max(0.,x+h*mean-yield/k)):0;stored=next;
  V impulse=n*j;a.push(impulse);b.push(-impulse);
  V v=a.velocity()-b.velocity(),t=v-n*dot(v,n);double speed=norm(t);
  if(speed>1e-10 && j>0){
   V d=t/speed;double mobility=a.inverse_mass(d)+b.inverse_mass(d);
   double f=std::min(mu*j,speed/mobility);a.push(d*(-f));b.push(d*f);impulse+=d*(-f);
   loss+=f*(speed-.5*f*mobility);
  }
  return {{j,stored,loss},closing,impulse,set};
 }
};
struct PlasticContact {double set=0;
 double push(double penetration,double closing,double k,double c,double yield,double hardening,double max_set,double h,Ledger& l){
  double excess=k*(penetration-set)-yield-hardening*set;
  if(excess>0){double flow=std::min(max_set-set,excess/(k+hardening));
   l.deformation+=flow*(yield+hardening*(set+.5*flow));set+=flow;}
  double spring=k*std::max(0.,penetration-set);
  if(!spring)return 0;
  double force=std::max(0.,spring+c*closing);
  l.heat+=(force-spring)*closing*h;return force;
 }
};
}
