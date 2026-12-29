// The shape of a car for the air (physics/hull.hpp): worked out once and shared by every car with that shape.
#include "internal.hpp"
#include <map>
#include <mutex>
#include "../physics/surface.hpp"
#include <cstdio>
#include <random>
#include <string>
#include <type_traits>
using namespace phys;
namespace {
std::mutex guard;std::map<double,std::shared_ptr<const Skin>> known;
// A solved shape as a file, so that a computer solves each one once. The number of the shape stands at both ends.
struct Store {
 std::FILE* file;bool out,good=true;
 void raw(void* p,std::size_t n){good=good && (out?std::fwrite(p,1,n,file):std::fread(p,1,n,file))==n;}
 template<class T> void one(T& x){static_assert(std::is_trivially_copyable_v<T>);raw(&x,sizeof x);}
 template<class T> void many(std::vector<T>& v){static_assert(std::is_trivially_copyable_v<T>);std::uint64_t n=v.size();one(n);if(!out){if(!good || n>50000000/sizeof(T)){good=false;return;}v.resize(n);}raw(v.data(),n*sizeof(T));}
 bool all(Skin& s,double id){
  double mark=id;one(mark);good=good && mark==id;if(!good)return false;
  many(s.hull.cells);many(s.hull.flow);many(s.hull.strength);one(s.hull.slender);one(s.hull.half);many(s.regions);many(s.table);many(s.pushed);one(s.under);one(s.aside);one(s.lean);one(s.back);one(s.front);one(s.foot);
  one(mark);return good=good && mark==id && s.hull.half>0 && s.hull.cells.size()==2*std::size_t(s.hull.half) && s.hull.flow.size()==s.hull.cells.size() && s.hull.strength.size()==std::size_t(s.hull.half)
   && s.table.size()==std::size_t(Skin::turns)*(Skin::tilts+1)*s.regions.size()*Skin::width && s.pushed.size()==s.table.size();}
};
std::string home;                                          // where the files lie: the start of their names
std::string place(double id){return home.empty()?home:home+std::to_string(std::uint64_t(id))+".bin";}
bool load(Skin& s,double id,const char* path){std::FILE* f=path && *path?std::fopen(path,"rb"):nullptr;if(!f)return false;Store t{f,false};const bool good=t.all(s,id);std::fclose(f);return good;}
void keep(Skin& s,double id,const char* path){
 if(!path || !*path)return;
 const std::string part=std::string(path)+"."+std::to_string(std::uint64_t(reinterpret_cast<std::uintptr_t>(&s)))+std::to_string(std::random_device{}());std::FILE* f=std::fopen(part.c_str(),"wb");if(!f)return;
 Store t{f,true};const bool good=t.all(s,id);if(std::fclose(f)!=0 || !good || std::rename(part.c_str(),path)!=0)std::remove(part.c_str());}
}
std::shared_ptr<const Skin> skin_of(double id){
 if(id==0)return nullptr;
 std::lock_guard<std::mutex> lock(guard);const auto k=known.find(id);if(k!=known.end())return k->second;
 if(auto old=std::make_shared<Skin>();load(*old,id,place(id).c_str()))return known[id]=std::move(old);
 throw std::invalid_argument("unknown shape for the air");
}
// `corners`: (along+1) x (across+1) points of the left half, from the tail to the nose and from the middle of the flat underside to the middle of the top. `region` of each cell, three places with -1 for none: which of `regions` it
// belongs to and on the other side; -1 none. `share`: how much of it is skin. Gives the number of the shape, which follows from what is in it.
extern "C" __attribute__((visibility("default"))) double engine_hull(const double* corners,int along,int across,const int* region,const int* other,const double* share,int regions,double height,double length,double floor,double half){
 if(!corners || !region || !other || !share || along<2 || across<2 || along*across>20000 || regions<1 || regions>64 || !(height>0) || !(length>0) || !(floor>0) || !(half>0))return -1;
 const int points=(along+1)*(across+1)*3,cells=along*across;for(int i=0;i<points;i++)if(!std::isfinite(corners[i]))return -1;
 std::uint64_t hash=1469598103934665603ull;auto mix=[&](const void* p,std::size_t n){const auto* b=static_cast<const unsigned char*>(p);for(std::size_t i=0;i<n;i++){hash^=b[i];hash*=1099511628211ull;}};
 mix(corners,points*sizeof(double));mix(region,cells*Cell::parts*sizeof(int));mix(other,cells*Cell::parts*sizeof(int));mix(share,cells*Cell::parts*sizeof(double));mix(&along,sizeof along);mix(&height,sizeof height);mix(&length,sizeof length);mix(&floor,sizeof floor);mix(&half,sizeof half);
 const double id=double(hash>>12)+1;                      // exact in a double
 std::lock_guard<std::mutex> lock(guard);if(known.count(id))return id;
 try{
  const std::string file=place(id);const char* path=file.c_str();if(auto old=std::make_shared<Skin>();load(*old,id,path)){known[id]=std::move(old);return id;}
  std::vector<Cell> given(cells);auto at=[&](int i,int j){return vec(corners+3*(i*(across+1)+j));};
  for(int i=0;i<along;i++)for(int j=0;j<across;j++){Cell& c=given[i*across+j];const int k=(i*across+j)*Cell::parts;
   c.corner[0]=at(i,j);c.corner[1]=at(i,j+1);c.corner[2]=at(i+1,j+1);c.corner[3]=at(i+1,j);
   for(int s=0;s<Cell::parts;s++){if(region[k+s]>=regions || other[k+s]>=regions || !(share[k+s]>=0 && share[k+s]<=1))return -1;c.region[s]=region[k+s];c.share[s]=region[k+s]<0?0:share[k+s];}}
  Hull hull;hull.build(std::move(given),height,length);for(int k=0;k<cells;k++)std::copy(other+k*Cell::parts,other+(k+1)*Cell::parts,hull.cells[cells+k].region);
  auto skin=std::make_shared<Skin>();skin->build(std::move(hull),regions,floor,half);
  const int a=along%2 || along<20?1:2,b=across%2 || across<20?1:2;std::vector<Cell> few;
  for(int i=0;i<along;i+=a)for(int j=0;j<across;j+=b){Cell c;c.corner[0]=at(i,j);c.corner[1]=at(i,j+b);c.corner[2]=at(i+a,j+b);c.corner[3]=at(i+a,j);few.push_back(c);}
  skin->pitch(few,height,length,floor,half);keep(*skin,id,path);known[id]=std::move(skin);
 }catch(const std::exception&){return -1;}
 return id;
}
// For tests and tools: the regions with middle, area vector and area (7 numbers each), then for one direction force, moment and mean pressure (7 each).
extern "C" __attribute__((visibility("default"))) int engine_skin(double id,const double* along,double* out,int most){
 try{const auto s=skin_of(id);if(!s || !along || !out)return -1;const V d=vec(along);if(!(std::abs(norm(d)-1)<1e-6))return -1;const auto l=s->look(d);const int n=std::min(most,int(s->regions.size()));
  for(int k=0;k<n;k++){const auto& r=s->regions[k];const auto f=s->read(k,l);const double v[]={r.at.x,r.at.y,r.at.z,r.face.x,r.face.y,r.face.z,r.area,f.force.x,f.force.y,f.force.z,f.moment.x,f.moment.y,f.moment.z,f.pressure};std::copy(v,v+14,out+14*k);}
  return n;}catch(...){return -1;}
}
// Velocity at a place for a stream of 1 m/s along each axis.
extern "C" __attribute__((visibility("default"))) int engine_stream(double id,const double* place,double* out){
 try{const auto s=skin_of(id);if(!s || !place || !out)return -1;const M m=s->hull.stream(vec(place));const V c[]={m.x,m.y,m.z};for(int i=0;i<3;i++){out[3*i]=c[i].x;out[3*i+1]=c[i].y;out[3*i+2]=c[i].z;}return 0;}catch(...){return -1;}
}
// What the shape makes of one piece follows from nothing but the shape and the place, direction and size of the piece. A car that has lost a part, or the same car once more, asks for
// nearly the same pieces again, and one answer takes thousands of cells, so the answers are kept. They are the numbers that would come out again.
namespace {
struct Met {M stream{};int near=-1;double off=0;bool whole=false;std::vector<Nudge> push;};      // whole: `push` is known too: force and moment of what the piece, a wing, changes on each region of the skin
using About=std::array<double,13>;std::map<About,std::shared_ptr<const Met>> met;std::mutex met_door;
About about(double id,const Piece& p){const Panel& a=p.panel;return {id,p.region>=0?100.+p.region:double(p.kind),a.at.x,a.at.y,a.at.z,a.out.x,a.out.y,a.out.z,a.ahead.x,a.ahead.y,a.ahead.z,a.span,a.chord};}
Met meet(const Skin& skin,const Piece& p){
 const Hull& hull=skin.hull;const int n=int(hull.cells.size());const V ahead{0,0,-1};Met o;o.stream=p.stream;
 if(p.region>=0){M m{{0,0,0},{0,0,0},{0,0,0}};double area=0;            // the mean over the region
  for(int i=0;i<n;i++)for(int s=0;s<Cell::parts;s++)if(hull.cells[i].region[s]==p.region){const double a=hull.cells[i].area*hull.cells[i].share[s];m.x+=hull.flow[i].x*a;m.y+=hull.flow[i].y*a;m.z+=hull.flow[i].z*a;area+=a;}
  o.stream={m.x/area,m.y/area,m.z/area};return o;}
 o.near=hull.nearest(p.panel.at);const Cell& c=hull.cells[o.near];o.off=dot(p.panel.at-c.at,c.out);
 if(p.kind==Piece::cover){o.stream=hull.flow[o.near];return o;}
 if(p.kind!=Piece::skin && (p.kind==Piece::duct || o.off>-.1)){
  // The mean over the piece, not closer than 5 cm to the skin, where the cells would show. What stands below the floor meets the stream as it comes.
  const int n=p.kind==Piece::free && p.panel.span>.5?10:1,m=n>1?3:1;const V side=cross(p.panel.out,p.panel.ahead),lift=c.out*std::max(0.,.05-o.off);M sum{{0,0,0},{0,0,0},{0,0,0}};
  for(int a=0;a<n;a++)for(int b=0;b<m;b++){const M f=hull.stream(p.panel.at+lift+side*(p.panel.span*((a+.5)/n-.5))+p.panel.ahead*(p.panel.chord*((b+.5)/m-.5)));sum.x+=f.x/(n*m);sum.y+=f.y/(n*m);sum.z+=f.z/(n*m);}
  o.stream=sum;}
 if(p.kind!=Piece::free || p.panel.area()<.03)return o;
 // What a wing changes on the skin.
 o.push.resize(skin.regions.size());o.whole=true;const double size=std::max(p.panel.span,p.panel.chord);
 for(int k=0;k<n;k++){const Cell& c=hull.cells[k];if(c.region[0]<0 || c.out.z<-.35)continue;      // behind a blunt end lies the wake
  const V run=hull.flow[k]*ahead,flow=run-c.out*dot(run,c.out);const V away=c.at-p.panel.at;const int m=dot(away,away)<4*size*size?3:1;double change=0;
  for(int a=0;a<m;a++)for(int b=0;b<m;b++)change-=4*dot(flow,vortex(p.panel,c.point((a+.5)/m,(b+.5)/m)))/(m*m);
  for(int s=0;s<Cell::parts;s++)if(c.share[s]>0 && c.region[s]>=0){const V f=c.out*(-change*c.area*c.share[s]);auto& to=o.push[c.region[s]];to.force+=f;to.moment+=cross(c.at-skin.regions[c.region[s]].at,f);}}
 return o;
}
std::shared_ptr<const Met> met_by(const Skin& skin,double id,const Piece& p){
 const About key=about(id,p);{std::lock_guard<std::mutex> l(met_door);const auto k=met.find(key);if(k!=met.end())return k->second;}
 auto o=std::make_shared<const Met>(meet(skin,p));std::lock_guard<std::mutex> l(met_door);if(met.size()>=4000)met.clear();return met[key]=std::move(o);
}
}
// The stream that the body makes at every piece of the car, and what the wings change on the skin near them.
void Build::meet_shape(){
 if(!skin)return;
 std::vector<std::shared_ptr<const Met>> all;all.reserve(pieces.size());
 for(auto& p:pieces){
  all.push_back(met_by(*skin,s.air_hull[0],p));const Met& o=*all.back();p.stream=o.stream;if(p.region>=0)continue;
  if(p.kind==Piece::cover){p.near=o.near;continue;}
  if(p.kind==Piece::skin)p.side=skin->foot;
  if(p.kind==Piece::ground)for(int k=0;k<=Channel::parts;k++){const double z=p.panel.at.z+p.panel.chord*(.5-double(k)/Channel::parts);p.along[k]=skin->below(skin->under,z);p.aside[k]=skin->below(skin->aside,z);
   const double place=std::clamp((z-skin->back)/(skin->front-skin->back),0.,1.);const int m=std::min(Skin::marks-2,int(place*(Skin::marks-1)));const double w=place*(Skin::marks-1)-m;
   for(int f=0;f<Skin::steps;f++)for(int r=0;r<Skin::steps;r++)for(int b=0;b<2;b++)p.lean[f][r][b][k]=float(skin->lean[f][r][b][m]*(1-w)+skin->lean[f][r][b][m+1]*w);}
 }
 std::vector<int> held(skin->regions.size(),-1);for(int i=0;i<int(pieces.size());i++)if(pieces[i].region>=0)held[pieces[i].region]=i;
 const Piece* outlet=nullptr;for(const auto& p:pieces)if(p.kind==Piece::ground && (!outlet || p.panel.at.z<outlet->panel.at.z))outlet=&p;
 for(int i=0;i<int(pieces.size());i++){const auto& p=pieces[i];if(!all[i]->whole)continue;
  // What a wing changes at the outlet of the gap: with its image in the ground, for the stream that runs there. It draws air through the gap or holds it back.
  if(outlet){const double y=.5*(outlet->panel.at.y-.5*outlet->panel.chord*outlet->panel.ahead.y),z=outlet->panel.at.z-.5*outlet->panel.chord*outlet->panel.ahead.z;
   pieces[i].draw=2*(vortex(p.panel,{0,y,z}).z+vortex(p.panel,{0,-y,z}).z);}
  std::vector<Nudge> sum(pieces.size());for(std::size_t r=0;r<held.size();r++)if(held[r]>=0)sum[held[r]]=all[i]->push[r];
  for(int j=0;j<int(pieces.size());j++)if(norm(sum[j].force)>1e-3)reach.push_back({i,j,sum[j].force,sum[j].moment});}
}
// For tests: mean pressure coefficient under each piece of a gap once its flow has settled. Rows as in phys::Gap: heights in front and behind, length, width, open side,
// its lip, friction, fins, sharp, edge, the plain gap at both ends. `along`: speed at the stations (4 to a piece, both ends) that the shape gives, then the speed at which it brings air in at the sides.
extern "C" __attribute__((visibility("default"))) int engine_gap(const double* rows,int n,const double* along,double* out){
 if(!rows || !along || !out || n<1 || n>Channel::most)return -1;
 for(int i=0;i<12*n;i++)if(!std::isfinite(rows[i]))return -1;
 Gap g[Channel::most];
 for(int i=0;i<n;i++){const double* r=rows+12*i;g[i]={r[0],r[1],r[2],r[3],r[4],r[5],r[6],std::max(1,int(r[7])),r[8]>.5,r[9]>.5};std::copy(along+4*i,along+4*i+5,g[i].along);std::copy(along+4*(n+i)+1,along+4*(n+i)+6,g[i].aside);g[i].even[0]=r[10];g[i].even[1]=r[11];}
 Channel c;for(int k=0;k<40;k++)c.solve(g,n,out);return 0;
}
// The profile below a shape, from its back end to its front, as given or with both ends at a height above the ground: place, speed along, speed at which air comes in at the edges.
extern "C" __attribute__((visibility("default"))) int engine_under(double id,double ahead,double behind,double* out){
 try{const auto s=skin_of(id);if(!s || !out)return -1;const bool level=!(ahead>0 && behind>0);const auto t=Skin::tilt(ahead,behind);
  auto more=[&](int b,int i){double v=0;for(int c=0;c<Skin::steps*Skin::steps;c++)v+=t.w[c]*s->lean[c/Skin::steps][c%Skin::steps][b][i];return level?0:v;};
  for(int i=0;i<Skin::marks;i++){out[3*i]=s->back+(s->front-s->back)*i/(Skin::marks-1);out[3*i+1]=s->under[i]+more(0,i);out[3*i+2]=s->aside[i]+more(1,i);}return Skin::marks;}catch(...){return -1;}
}
// Where solved shapes are kept: the start of the names of their files. Files of other laws need another start.
// The drawn metal of the parts (physics/surface.hpp): the file with their triangles. Returns how many surfaces it holds, or -1; a second file is refused.
extern "C" __attribute__((visibility("default"))) int engine_metal(const char* path){try{return path?phys::surfaces().open(path):-1;}catch(const std::exception&){return -1;}}
extern "C" __attribute__((visibility("default"))) void engine_hull_home(const char* start){std::lock_guard<std::mutex> lock(guard);home=start?start:"";}
