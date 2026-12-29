// The land beside the road, as race/track.js and race/world.js draw it: a strip of triangles behind each rail, twelve points across every 4 m, over the grid of the hills.
// The same heights, the same blend beside the road and the same triangles, so that what lies on this ground lies on the drawn one. Whoever changes one side has to change the other;
// test_land.py compares the two.
#include <mutex>
#include <stdexcept>
#include "internal.hpp"
namespace {
constexpr double pace=4,verge=-.04,behind[]={1.2,2.5,4.5,8,14,23,36,54,82};
constexpr int rows=12,wide=8;                        // points across a strip; side of a cell of the index, m
double mix(double a,double b,double t){return a+(b-a)*t;}
double fade(double a,double b,double x){const double t=std::min(1.,std::max(0.,(x-a)/(b-a)));return t*t*(3-2*t);}
double hash(double x,double y){const double v=std::sin(x*127.1+y*311.7)*43758.5453;return v-std::floor(v);}
double noise(double x,double y){
 const double i=std::floor(x),j=std::floor(y),a=fade(0,1,x-i),b=fade(0,1,y-j);
 return mix(mix(hash(i,j),hash(i+1,j),a),mix(hash(i,j+1),hash(i+1,j+1),a),b);
}
struct Near {double d,past,h,along;int i,side;};
struct Maker {
 std::vector<Station> road;Land& l;int n;std::vector<int> first,next;double left,low;int nx,nz;       // stations by cells of 32 m
 Maker(const std::vector<Station>& r,Land& land):road(r),l(land),n(int(r.size())),next(r.size(),-1){
  // The page gets the middle of the road in whole centimetres. Where two parts meet, a centimetre decides which of two triangles is there.
  for(auto& a:road){a.p.x=std::round(a.p.x*100)/100;a.p.z=std::round(a.p.z*100)/100;}
  for(int i=0;i<n;i++){V d=road[(i+1)%n].p-road[(i+n-1)%n].p;d.y=0;road[i].t=unit(d);}
  left=low=1e18;double right=-1e18,high=-1e18;for(const auto& a:road){left=std::min(left,a.p.x);right=std::max(right,a.p.x);low=std::min(low,a.p.z);high=std::max(high,a.p.z);}
  left=std::floor(left/32);low=std::floor(low/32);nx=int(std::floor(right/32)-left)+1;nz=int(std::floor(high/32)-low)+1;first.assign(std::size_t(nx)*nz,-1);
  for(int i=n;i--;){int& f=first[std::size_t(int(std::floor(road[i].p.z/32)-low))*nx+int(std::floor(road[i].p.x/32)-left)];next[i]=f;f=i;}}
 static double camber(double b,double y,double half,double lane){return b!=0?std::abs(b)*std::min(0.,std::max(-lane,(b>0?y:-y)+half-.7-lane)):0;}
 // Position beside station i.
 V at(int i,double y)const{const auto& a=road[i];return {a.p.x-a.t.z*y,a.p.y+camber(a.bank,y,a.half,a.lane),a.p.z+a.t.x*y};}
 Near nearest(double x,double z,double reach)const{
  const int r=int(std::ceil(reach/32)),a=int(std::floor(x/32)-left),b=int(std::floor(z/32)-low);double best=reach*reach;int k=-1;
  for(int j=std::max(0,b-r);j<=std::min(nz-1,b+r);j++)for(int i=std::max(0,a-r);i<=std::min(nx-1,a+r);i++)
   for(int s=first[std::size_t(j)*nx+i];s>=0;s=next[s]){const double p=road[s].p.x-x,q=road[s].p.z-z,d=p*p+q*q;if(d<best){best=d;k=s;}}
  if(k<0)return {1e9,1e9,0,0,-1,1};
  const auto& c=road[k];const double u=(x-c.p.x)*c.t.x+(z-c.p.z)*c.t.z,t=std::min(1.,std::abs(u)/pace),right=(z-c.p.z)*c.t.x-(x-c.p.x)*c.t.z;
  const auto& o=road[(k+(u>0?1:n-1))%n];const int g=right<0?0:1;const double half=mix(c.half,o.half,t),d=std::sqrt(std::max(0.,best-u*u));
  return {d,d-mix(c.rail[g],o.rail[g],t),mix(c.p.y,o.p.y,t)+camber(mix(c.bank,o.bank,t),right,half,mix(c.lane,o.lane,t)),k*pace+u,k,right<0?-1:1};
 }
 // Cuttings and embankments behind the rail. The ground beside the pit boxes is level.
 double bank(const Near& q)const{
  if(q.past<1.2 || q.past>48)return 0;
  const double level=l.level_to>l.level_from && q.side>0?fade(l.level_from-22,l.level_from-2,q.along)*fade(l.level_to+22,l.level_to+2,q.along):0,v=noise(q.along/95+q.side*13+40,q.side*3+8)-.42;
  return v*5.2*(1-level)*fade(1.2,7.5,q.past)*fade(48,16,q.past);
 }
 double ground(double x,double z)const{const Near q=nearest(x,z,90);if(q.i<0)return l.hill(x,z);return mix(q.h+verge,l.hill(x,z),fade(1.2,50,q.past))+bank(q);}
 double row(int i,int side,int j)const{const auto& a=road[i];const double h=a.half,r=a.rail[side>0],gap=r-h;return j>2?r+behind[j-3]:j?r-(j==1?gap*.6:std::min(.6,gap*.2)):h+std::min(.3,gap*.2);}
 void make(){
  // How far the ground beside each station belongs to this part of the road, and not to another one or to the far side of the same bend. Both parts meet there at one height.
  std::vector<float> limit(2*n,1e9f),lift(2*n),from(2*n);        // single, as on the page: a point can lie exactly on the limit
  for(int i=0;i<n;i++)for(int side:{-1,1}){
   auto foreign=[&](double y){const V p=at(i,side*y);return nearest(p.x,p.z,y).d<y*.985-.35;};
   auto height=[&](double y){const V p=at(i,side*y);return ground(p.x,p.z);};
   const double inner=road[i].rail[side>0]+1.2;double close=0;
   for(int j=0;j<rows;j++){const double y=row(i,side,j);
    if(foreign(y)){double far=y;for(int k=0;k<5;k++){const double m=(close+far)/2;(foreign(m)?far:close)=m;}
     const int k=2*i+(side>0);limit[k]=float(close);from[k]=float(std::min(inner,close*.8));lift[k]=float((height(close+.7)-height(close-.7))/2);break;}
    close=y;}}
  l.points.resize(std::size_t(2)*n*rows);
  for(int i=0;i<n;i++)for(int g=0;g<2;g++)for(int j=0;j<rows;j++){
   // Past the seam the strip turns straight down, so that no gap shows.
   const int side=g?1:-1,k=2*i+g;const double y=row(i,side,j),end=limit[k];const bool past=y>end,deep=past && j>0 && row(i,side,j-1)>end;
   V p=at(i,side*(past?end-.7:y));const double h=ground(p.x,p.z)+(lift[k]!=0?lift[k]*fade(from[k],end,past?end:y):0);if(past)p=at(i,side*(end+1.6));
   l.points[std::size_t(k)*rows+j]={p.x,h-(deep?5:past?.12:0),p.z};}
  // An index of the triangles by cells, and for each cell the road that runs through it.
  double a=1e18,b=1e18,c=-1e18,d=-1e18;for(const auto& p:l.points){a=std::min(a,p.x);c=std::max(c,p.x);b=std::min(b,p.z);d=std::max(d,p.z);}
  l.left=std::floor(a/wide);l.low=std::floor(b/wide);l.across=int(std::floor(c/wide)-l.left)+1;l.deep=int(std::floor(d/wide)-l.low)+1;
  l.start.assign(std::size_t(l.across)*l.deep+1,0);l.course.assign(std::size_t(l.across)*l.deep,-1);
  auto each=[&](auto&& f){for(int t=0;t<4*n*(rows-1);t++){const Land::Point* p[3];l.corners(t,p);
   const int i0=int(std::floor(std::min({p[0]->x,p[1]->x,p[2]->x})/wide)-l.left),i1=int(std::floor(std::max({p[0]->x,p[1]->x,p[2]->x})/wide)-l.left),
             j0=int(std::floor(std::min({p[0]->z,p[1]->z,p[2]->z})/wide)-l.low),j1=int(std::floor(std::max({p[0]->z,p[1]->z,p[2]->z})/wide)-l.low);
   for(int j=j0;j<=j1;j++)for(int i=i0;i<=i1;i++)f(std::size_t(j)*l.across+i,t);}};
  each([&](std::size_t k,int){l.start[k+1]++;});for(std::size_t k=1;k<l.start.size();k++)l.start[k]+=l.start[k-1];
  l.list.resize(l.start.back());auto to=l.start;l.spans.resize(l.list.size()+8,{255,255,255,255});each([&](std::size_t k,int t){
   // What it covers of the cell, in 32nds of a metre and a little more: most triangles are ruled out by that.
   const Land::Point* p[3];l.corners(t,p);const double x=(l.left+double(k%l.across))*wide,z=(l.low+double(k/l.across))*wide;
   auto low=[](double a,double b,double c,double from){return static_cast<unsigned char>(std::min(255.,std::max(0.,std::floor((std::min({a,b,c})-from)*32)-1)));};
   auto high=[](double a,double b,double c,double from){return static_cast<unsigned char>(255-std::min(255.,std::max(0.,std::floor((std::max({a,b,c})-from)*32)+1)));};
   l.spans[to[k]]={low(p[0]->x,p[1]->x,p[2]->x,x),high(p[0]->x,p[1]->x,p[2]->x,x),low(p[0]->z,p[1]->z,p[2]->z,z),high(p[0]->z,p[1]->z,p[2]->z,z)};l.list[to[k]++]=t;});
  for(int j=0;j<l.deep;j++)for(int i=0;i<l.across;i++){const Near q=nearest((l.left+i+.5)*wide,(l.low+j+.5)*wide,40);if(q.i>=0 && q.past<.75*wide+2.5)l.course[std::size_t(j)*l.across+i]=q.i;}
  l.sunk.resize(l.grid.size());
  for(int j=0;j<l.nz;j++)for(int i=0;i<l.nx;i++){const double e=nearest(l.ox+i*l.cell,l.oz+j*l.cell,84).d;l.sunk[std::size_t(j)*l.nx+i]=float(e<84?mix(7,.4,fade(40,84,e)):.1);}
 }
};
}
Land::Land(const std::vector<Station>& road,const unsigned char* data,std::size_t size,const unsigned char* trees,int w,int h,double from,double to):
 level_from(from),level_to(to),n(int(road.size())),wood_x(w),wood_z(h){
 std::int32_t head[4];float origin[2];if(size<24)throw std::invalid_argument("the land is too short");
 std::memcpy(head,data,16);std::memcpy(origin,data+16,8);nx=head[0];nz=head[1];cell=head[2];base=head[3];ox=origin[0];oz=origin[1];
 if(nx<2 || nz<2 || cell<1 || std::size_t(nx)>size || std::size_t(nz)>size || size!=24+2*std::size_t(nx)*nz)throw std::invalid_argument("the land does not have the size that it names");
 grid.resize(std::size_t(nx)*nz);std::memcpy(grid.data(),data+24,2*grid.size());if(trees && w>1 && h>1)cover.assign(trees,trees+std::size_t(w)*h);Maker(road,*this).make();
}
double Land::hill(double x,double z)const{
 const double u=std::min(nx-1.001,std::max(0.,(x-ox)/cell)),v=std::min(nz-1.001,std::max(0.,(z-oz)/cell));const int i=int(u),j=int(v);const double a=u-i,b=v-j;const auto* g=&grid[std::size_t(j)*nx+i];
 return base+mix(mix(g[0],g[1],a),mix(g[nx],g[nx+1],a),b)/50;
}
// Two triangles between each two points across and two stations; both sides share their order along the strip.
void Land::corners(int t,const Point* (&p)[3])const{
 const int quad=t/2,j=quad%(rows-1),strip=quad/(rows-1),g=strip%2,i=strip/2;const Point *a=&points[std::size_t(2*i+g)*rows+j],*b=&points[std::size_t(2*((i+1)%n)+g)*rows+j];
 if(g){if(t%2)p[0]=a+1,p[1]=b+1,p[2]=b;else p[0]=a,p[1]=a+1,p[2]=b;}
 else {if(t%2)p[0]=a,p[1]=b,p[2]=b+1;else p[0]=a+1,p[1]=a,p[2]=b+1;}
}
double Land::height(double x,double z)const{
 const double u=std::min(nx-1.001,std::max(0.,(x-ox)/cell)),v=std::min(nz-1.001,std::max(0.,(z-oz)/cell));const int i=int(u),j=int(v);const double a=u-i,b=v-j;const std::size_t g=std::size_t(j)*nx+i;
 auto h=[&](std::size_t q){return base+grid[q]/50.-sunk[q];};
 double best=a+b<=1?h(g)*(1-a-b)+h(g+1)*a+h(g+nx)*b:h(g+nx+1)*(a+b-1)+h(g+1)*(1-b)+h(g+nx)*(1-a);
 const double p=std::floor(x/wide)-left,q=std::floor(z/wide)-low;
 if(p>=0 && q>=0 && p<across && q<deep){const std::size_t k=std::size_t(q)*across+std::size_t(p);
  // The upper limits are stored from the other end, so that all four are lower limits, eight triangles at a time.
  const int e=int((x-std::floor(x/wide)*wide)*32),f=int((z-std::floor(z/wide)*wide)*32);unsigned char here[32];
  for(int i=0;i<8;i++){here[4*i]=static_cast<unsigned char>(e);here[4*i+1]=static_cast<unsigned char>(255-e);here[4*i+2]=static_cast<unsigned char>(f);here[4*i+3]=static_cast<unsigned char>(255-f);}
  for(int from=start[k],end=start[k+1];from<end;from+=8){
   std::uint32_t out[8];{unsigned char t[32];const unsigned char* w=spans[from].data();for(int i=0;i<32;i++)t[i]=here[i]<w[i];std::memcpy(out,t,32);}
   for(int m=from;m<std::min(end,from+8);m++){if(out[m-from])continue;const Point* c[3];corners(list[m],c);const double bx=c[1]->x-c[0]->x,bz=c[1]->z-c[0]->z,cx=c[2]->x-c[0]->x,cz=c[2]->z-c[0]->z,d=bx*cz-bz*cx;if(d==0)continue;
   const double s=((x-c[0]->x)*cz-(z-c[0]->z)*cx)/d,t=(bx*(z-c[0]->z)-bz*(x-c[0]->x))/d;if(s<-1e-9 || t<-1e-9 || s+t>1+1e-9)continue;
   best=std::max(best,c[0]->y*(1-s-t)+c[1]->y*s+c[2]->y*t);}}}
 return best;
}
int Land::road(double x,double z)const{
 const double p=std::floor(x/wide)-left,q=std::floor(z/wide)-low;return p>=0 && q>=0 && p<across && q<deep?course[std::size_t(q)*across+std::size_t(p)]:-1;
}
// Woodland or not at points 5 m apart (1 or 0, tools/build_cover.py); the border lies halfway between them.
bool Land::forest(double x,double z)const{
 if(cover.empty())return false;
 const double size=5,u=std::min(wood_x-1.01,std::max(0.,(x-ox)/size-.5)),v=std::min(wood_z-1.01,std::max(0.,(z-oz)/size-.5));const int i=int(u),j=int(v);const double a=u-i,b=v-j;const auto* c=&cover[std::size_t(j)*wood_x+i];
 return mix(mix(c[0],c[1],a),mix(c[wood_x],c[wood_x+1],a),b)>.5;
}
// The same road and the same land are made once and shared.
static std::shared_ptr<const Land> land_beside(const std::vector<Station>& road,const unsigned char* data,std::size_t size,const unsigned char* trees,int w,int h,double from,double to){
 static std::mutex lock;static std::vector<std::pair<std::uint64_t,std::shared_ptr<const Land>>> kept;
 std::uint64_t mark=14695981039346656037ull;auto stir=[&](const void* p,std::size_t bytes){auto q=static_cast<const unsigned char*>(p);for(std::size_t i=0;i<bytes;i++)mark=(mark^q[i])*1099511628211ull;};
 for(const auto& a:road){const double v[]={a.p.x,a.p.y,a.p.z,a.half,a.rail[0],a.rail[1],a.bank,a.lane};stir(v,sizeof v);}
 stir(data,size);if(trees)stir(trees,std::size_t(w)*h);stir(&from,sizeof from);stir(&to,sizeof to);
 std::lock_guard<std::mutex> hold(lock);for(auto& [m,l]:kept)if(m==mark)return l;
 auto made=std::make_shared<const Land>(road,data,size,trees,w,h,from,to);if(kept.size()>7)kept.erase(kept.begin());kept.emplace_back(mark,made);return made;
}
// Give an empty world with a course its land: the bytes of terrain.bin, the cover with trees (or none), and between which places along the road the pit boxes stand.
extern "C" __attribute__((visibility("default"))) int world_land(World* w,const unsigned char* data,long size,const unsigned char* trees,int across,int deep,double from,double to){
 if(!w || !data || size<0 || !w->cars.empty() || !w->track->course || across<0 || deep<0 || across>20000 || deep>20000)return -1;
 try{auto t=std::make_shared<Track>(*w->track);t->land=land_beside(t->stations,data,std::size_t(size),trees,across,deep,from,to);w->track=t;return 0;}catch(...){return -1;}
}
