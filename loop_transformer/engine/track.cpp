#include "internal.hpp"
// Each periodic height term uses the same 256 phases. The residual is at most pi/256.
static inline double roughness_sine(double phase){
 struct Phases {
  struct Pair {double sin,cos;} p[256];
  Phases(){for(int i=0;i<256;i++){double a=(2*pi/256)*i;p[i]={std::sin(a),std::cos(a)};}}
 };
 static const Phases phases;
 if(!(std::abs(phase)<=1e7))return std::sin(phase);
 double k=std::nearbyint(phase*(128/pi));
 // The binary high part multiplies exactly across the supported range.
 constexpr double high=.02454376220703125,low=-6.96008609903245106e-8; // pi/128 - high
 double d=(phase-k*high)-k*low,x=d*d;
 const auto& p=phases.p[unsigned(int(k))&255u];
 return p.sin*(1+x*(-.5+x*(1./24.-x/720)))+p.cos*(d+d*x*(-1./6+x*(1./120.-x/5040)));
}
Track::Track(const double* data,int n,const double* surface,const double* width):course(surface!=nullptr),stations(n){
 for(int i=0;i<n;i++){auto& a=stations[i];const double* p=data+5*i;
  a.p={p[0],p[2],p[1]};a.bend=p[3];if(surface){a.line=surface[2*i];a.bank=surface[2*i+1];}
  if(width){const double* w=width+4*i;a.half=w[0];a.rail[0]=w[1];a.rail[1]=w[2];a.lane=w[3];}}
 for(int i=0;i<n;i++){
  V prev=stations[(i+n-1)%n].p,next=stations[(i+1)%n].p;
  V d=next-prev;d.y=0;stations[i].t=unit(d);
  d=next-stations[i].p;d.y=0;stations[i].d=std::max(.001,norm(d));
  double left=stations[i].p.y-prev.y,right=next.y-stations[i].p.y;
  stations[i].inv_scale=4/stations[i].d;stations[i].slope=right/stations[i].d;
  // Maximum excess above the segment tangent on the adjacent two segments either side.
  for(int k=-2;k<=3;k++){
   double h=stations[(i+k+2*n)%n].p.y-stations[i].p.y-k*right;
   stations[i].ground_rise=std::max(stations[i].ground_rise,h);}
  stations[i].changing=std::abs(left-right)>.0001 || std::abs(right-(stations[(i+2)%n].p.y-next.y))>.0001;}
 for(int i=0;i<n;i++){
  auto& a=stations[i];const auto& b=stations[(i+1)%n];V span=b.p-a.p;
  a.h1=a.t*a.d;a.h2=span*3-a.h1*2-b.t*a.d;a.h3=(a.t+b.t)*a.d-span*2;
  a.h1.y=span.y;a.h2.y=a.h3.y=0;a.normal_y=1/std::sqrt(1+a.slope*a.slope);}
}
Road Track::at(double s)const{
 Road r;r.s=s;
 int n=int(stations.size());
 if(!n){r.p.z=s;return r;}
 double u=s*.25;if(u<0 || u>=n){u=std::fmod(u,n);if(u<0)u+=n;}
 int i=int(u);if(i==n)i=0;double t=u-std::floor(u);
 const auto& a=stations[i];r.profile=a.changing?this:nullptr;r.wild=land?this:nullptr;r.index=i;r.frac=t;r.ground_rise=a.ground_rise;const auto& b=stations[(i+1)%n];
 r.p=a.p+(a.h1+(a.h2+a.h3*t)*t)*t;r.ahead=unit(a.t*(1-t)+b.t*t);
 if(course){r.course=true;r.line=a.line+t*(b.line-a.line);r.bank=a.bank+t*(b.bank-a.bank);
  r.bank_grade=(b.bank-a.bank)/a.d;r.kerb=std::abs(a.bend)>=.0075;}
 r.half=a.half+t*(b.half-a.half);const double per=.25*a.inv_scale;r.half_grade=(b.half-a.half)*per;r.lane=a.lane;
 for(int k=0;k<2;k++){r.rail[k]=a.rail[k]+t*(b.rail[k]-a.rail[k]);r.rail_grade[k]=(b.rail[k]-a.rail[k])*per;}
 r.left={r.ahead.z,0,-r.ahead.x};r.scale=a.d/4;r.inv_scale=a.inv_scale;r.slope=a.slope;
 r.normal=(V{0,1,0}-r.ahead*a.slope)*a.normal_y;r.bend=a.bend+(b.bend-a.bend)*t;
 return r;
}
Road Track::project(V p,Road r)const{
 if(stations.empty()){Road r=at(p.z);r.y=-p.x;return r;}
 for(int i=0;i<3;i++){
  double off=-dot(p-r.p,r.left);
  double ds=clip(dot(p-r.p,r.ahead)/(r.scale*std::max(.5,1-off*r.bend)),-16.,16.);
  if(std::abs(ds)<.00001)break;
  r=at(r.s+ds);}
 r.y=-dot(p-r.p,r.left);return r;
}
int Track::span(const Road& r,V point,double& x)const{
 int n=int(stations.size());if(!n){x=0;return 0;}
 double u=r.frac+.25*r.inv_scale*dot(point-r.p,r.ahead);
 if(std::abs(u)>=n)u=std::fmod(u,n);
 int offset=int(std::floor(u));x=4*(u-offset);
 return (r.index+offset+n)%n;
}
static const Station& profile_segment(const Road& r,double ahead,double& t){
 const auto& list=r.profile->stations;double u=r.frac+ahead*(.25*r.inv_scale);
 // A detached body can travel many circuits away from its owner's seed.
 int n=int(list.size());if(std::abs(u)>=n)u=std::fmod(u,n);
 int offset=int(std::floor(u)),i=r.index+offset;t=u-offset;
 if(i<0 || i>=n){i%=n;if(i<0)i+=n;}
 return list[i];
}
static double profile_height(const Road& r,double advance){
 double t;const auto& a=profile_segment(r,advance,t);return a.p.y+t*a.h1.y;
}
// Mesh in race/world.js, measured from the edge of the tarmac. At the outer edge the block drops to the soil.
static constexpr double edges[]={-.05,.18,.62,.98},levels[]={.028,.060,.072,.045};
// Earth is filled up to the tarmac and to the back of the kerb and falls away from there by 12 %, the usual crossfall of a German verge, down to the level ground.
static constexpr double verge_level=-.04,verge_fall=.12;
static double verge_height(const Road& r,double past,double& gradient){
 const double at=r.kerb?levels[3]-verge_fall*(past-edges[3]):-verge_fall*past;
 gradient=at>verge_level?-verge_fall:0;return std::max(at,verge_level);
}
static double kerb_profile(double y,double& gradient){
 int i=y<edges[1]?0:y<edges[2]?1:2;
 gradient=(levels[i+1]-levels[i])/(edges[i+1]-edges[i]);
 return levels[i]+gradient*(y-edges[i]);
}
// The banked concrete lane begins a lip inside the low edge of the tarmac. Above it the road is level.
static constexpr double lip=.7;
static double bank_arm(const Road& r,double advance,double bank,double right,bool& slab){
 double foot=lip-r.half-advance*r.half_grade,x=std::copysign(1.,bank)*right-foot;
 slab=x>0 && x<r.lane;return clip(x,0.,r.lane)-r.lane;
}
static double camber_height(const Road& r,double advance,double right){
 double crossfall=r.bank+advance*r.bank_grade;if(crossfall==0)return 0;
 bool slab;return std::abs(crossfall)*bank_arm(r,advance,crossfall,right,slab);
}
// How far behind its rail a place beside the road lies; less than 0 in front of it.
static double behind_rail(const Road& r,double along,double right){const int k=right>0;return std::abs(right)-r.rail[k]-along*r.rail_grade[k];}
// From 1.2 m behind the rail on the ground is that of the land; over the half metre before it the verge goes over into it.
static constexpr double wild_from=.7,wild_full=1.2;
static double lie(const Road& r,V p,double past,int& surface);
// Height of the ground on or beside this road, without the fine roughness.
static double lay(const Road& r,V p,int& surface){
 const V d=p-r.p;const double u=dot(d,r.ahead),right=-dot(d,r.left);
 if(const double past=behind_rail(r,u,right);past>wild_from)return lie(r,p,past,surface);
 surface=std::abs(right)<=r.half+u*r.half_grade?0:2;return bed(r,p);
}
static double lie(const Road& r,V p,double past,int& surface){
 const Land& land=*r.wild->land;
 // Another part of the road, or the far side of the same bend.
 if(past>wild_from)if(const int k=land.road(p.x,p.z);k>=0){const int n=int(r.wild->stations.size()),apart=std::abs(k-r.index)%n;
  if(std::min(apart,n-apart)>6){Road o=r.wild->project(p,4.*k);const double other=behind_rail(o,dot(p-o.p,o.ahead),o.y);
   if(other<past && other<wild_full){if(other<=wild_from){o.wild=nullptr;return lay(o,p,surface);}
    o.wild=nullptr;const double t=(other-wild_from)/(wild_full-wild_from),w=t*t*(3-2*t);surface=land.forest(p.x,p.z) && w>.9?3:2;return (1-w)*bed(o,p)+w*land.height(p.x,p.z);}}}
 const double t=std::min(1.,(past-wild_from)/(wild_full-wild_from)),w=t*t*(3-2*t);surface=w>.9 && land.forest(p.x,p.z)?3:2;
 const double h=land.height(p.x,p.z);if(w>=1)return h;
 Road o=r;o.wild=nullptr;return (1-w)*bed(o,p)+w*h;
}
V surface_normal(const Road& r,V point){
 if(r.wild)if(const V d=point-r.p;behind_rail(r,dot(d,r.ahead),-dot(d,r.left))>wild_from){
  constexpr double e=.1;int s;const double x=lay(r,point+V{e,0,0},s)-lay(r,point-V{e,0,0},s),z=lay(r,point+V{0,0,e},s)-lay(r,point-V{0,0,e},s);return unit(V{-x,2*e,-z});}
 if(!r.profile && !r.course)return r.normal;
 double along=dot(point-r.p,r.ahead),slope=r.slope,ny=r.normal.y,across=0;
 if(r.profile){double t;const auto& seg=profile_segment(r,along,t);slope=seg.slope;ny=seg.normal_y;}
 if(r.course){
  double right=-dot(point-r.p,r.left),y=std::abs(right),b=r.bank+along*r.bank_grade;
  double half=r.half+along*r.half_grade;
  if(b!=0){bool slab;double arm=bank_arm(r,along,b,right,slab);across=slab?b:0;
   slope+=arm*std::copysign(1.,b)*r.bank_grade+(slab?std::abs(b)*r.half_grade:0.);}
  if(r.kerb && y-half>=edges[0] && y-half<edges[3]){
   double k;kerb_profile(y-half,k);across+=k*std::copysign(1.,right);
  }else if(y>=half){double k;verge_height(r,y-half,k);across+=k*std::copysign(1.,right);
  }else across-=.07*right/(half*half); // the crown's grade along a widening road is below .0005
 }
 V n=V{0,1,0}-r.ahead*slope+r.left*across;
 if(!r.course)return n*ny;
 if(!r.bank && !r.bank_grade && std::abs(across)<.012){
  // Level crown is below 1.2%. Series for (1+x)^(-1/2), remainder < 1e-12.
  double a=across*ny,x=a*a;return n*(ny*(1+x*(-.5+.375*x)));
 }
 return unit(n);
}
double terrain(const Road& r,V p,int& surface,bool flat){
 if(flat){surface=0;return 0;}
 V delta=p-r.p;double u=dot(delta,r.ahead);
 double off=std::abs(dot(delta,r.left)),s=r.s+u*r.inv_scale;
 double height=r.p.y+u*r.slope,half=r.half+u*r.half_grade;
 if(r.profile)height=profile_height(r,u);
 if(r.course){
  double right=-dot(delta,r.left);height+=camber_height(r,u,right);
  if(bool slab=false;r.bank>.05 && (bank_arm(r,u,r.bank,right,slab),slab))
   height-=.002*std::max(0.,1-std::abs(std::remainder(s,3.))/.035);
  if(r.kerb && off-half>=edges[0] && off-half<edges[3]){
   surface=1;double k;
   double joint=std::max(0.,1-std::abs(std::remainder(s,1.5))/.045);
   return height+kerb_profile(off-half,k)-.003*joint;
  }
  if(off<=half){surface=0;height+=.035*(1-off*off/(half*half));}
  else {
   if(r.wild)if(const double past=behind_rail(r,u,right);past>wild_from)return lie(r,p,past,surface)+.006*roughness_sine(s*1.8+off);
   surface=2;double k;return height+verge_height(r,off-half,k)+.006*roughness_sine(s*1.8+off);}
 }else surface=off<=half?0:(off<half+.9 && std::abs(r.bend)>.0075?1:2);
 if(surface==1)return height+.024*(1-std::cos(2*pi*s/.82));
 if(surface==2)return height-.024+.006*roughness_sine(s*1.8+off);
 return height+.0009*roughness_sine(1.31*s+.3*off)+.00045*roughness_sine(3.64*s-.7*off);
}
// The surface under a panel: slope, vertical curvature, crown, crossfall and kerb. A panel is far larger than the fine texture, which averages out.
double bed(const Road& r,V p){
 V delta=p-r.p;const double u=dot(delta,r.ahead),right=-dot(delta,r.left);
 double height=r.profile?profile_height(r,u):r.p.y+u*r.slope;
 if(!r.course)return height;
 if(r.wild)if(const double past=behind_rail(r,u,right);past>wild_from){int s;return lie(r,p,past,s);}
 height+=camber_height(r,u,right);
 const double off=std::abs(right),half=r.half+u*r.half_grade,past=off-half;
 if(r.kerb && past>=edges[0] && past<edges[3]){double k;return height+kerb_profile(past,k);}
 double k;return height+(past<=0?.035*(1-off*off/(half*half)):verge_height(r,past,k));
}
double patch_height(const Road& r,V p,V dx,V dz,int& surface,bool plate){
 surface=0;if(plate)return 0;
 V offset=p-r.p;
 double x=dot(dx,r.left),z=dot(dz,r.left),ax=dot(dx,r.ahead),az=dot(dz,r.ahead);
 double lateral=dot(offset,r.left),width=std::abs(x)+std::abs(z);
 double centre=dot(offset,r.ahead),u=r.frac+centre*(.25*r.inv_scale),along=0;
 if(r.profile)along=(std::abs(ax)+std::abs(az))*(.25*r.inv_scale);
 if(std::abs(lateral)>width && std::abs(lateral)+width<=r.half+centre*r.half_grade-.01+(r.course && r.kerb?edges[0]:0.) &&
    (!r.course || (r.bank==0 && r.bank_grade==0)) &&
    (!r.profile || std::floor(u-along)==std::floor(u+along))){
  // The four affine phases average to sin(centre)*cos(dx)*cos(dz).
  double side=std::copysign(1.,lateral),s=r.s+centre*r.inv_scale,off=std::abs(lateral);
  double a1=1.31*r.inv_scale,a2=3.64*r.inv_scale,b1=.30*side,b2=-.70*side;
  auto cosine=[](double a){if(std::abs(a)>.35)return std::cos(a);
   double x=a*a;return 1+x*(-.5+x*(1./24.-x/720));};
  double h=r.p.y+centre*r.slope;
  if(r.profile)h=profile_height(r,centre);
  if(r.course){double half=r.half+centre*r.half_grade;h+=.035*(1-(lateral*lateral+x*x+z*z)/(half*half));}
  return h+.0009*roughness_sine(1.31*s+.3*off)*cosine(a1*ax+b1*x)*cosine(a1*az+b1*z)
          +.00045*roughness_sine(3.64*s-.7*off)*cosine(a2*ax+b2*x)*cosine(a2*az+b2*z);
 }
 double height=0;
 for(double z:{-1.,1.})for(double x:{-1.,1.}){
  int material;height+=.25*terrain(r,p+dz*z+dx*x,material,false);surface=std::max(surface,material);}
 return height;
}
double Track::ground(V p)const{
 if(stations.empty())return 0;
 int at=0;double best=1e300;
 for(std::size_t i=0;i<stations.size();i++){V d=stations[i].p-p;double dist=d.x*d.x+d.z*d.z;
  if(dist<best){best=dist;at=int(i);}}
 auto r=project(p,at*4.);int surface;return terrain(r,p,surface,false);
}
