#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <vector>
#include "crew.hpp"
#include "motion.hpp"
// The surface of a piece as it is drawn: triangles, and a grid that finds the nearest of them. Sheets have two sides and an end. Nothing here is rounded off
// to a box, so a point that comes near meets the real face, with its real slope, and beyond its edge it meets nothing. SI units.
namespace phys {
struct Surface {
 struct Face {float a[3],b[3],c[3],n[3];};
 static constexpr double cell=.03,reach=.012;          // m, the grid, and how near a point has to be to get its exact nearest place
 // Eight entries of the list side by side: the plane and a ball round each triangle. What they rule out cannot be the answer, by a margin above their rounding.
 struct Eight {float n[3][8],d[8],c[3][8],r[8];};
 std::vector<Eight> eights;static constexpr float slack=2e-5f;
 std::vector<Face> faces;std::vector<V> points;V low{},high{},middle{};int nx=0,ny=0,nz=0;std::vector<int> first,list;std::vector<std::uint8_t> off;      // off: cells to the nearest cell with metal
 static V at(const float* p){return {p[0],p[1],p[2]};}
 struct Near {V at,n;double d=1e30;};                  // the nearest place, the normal of its face, which may point to either side, and how far it is
 static V nearest(V p,V a,V b,V c){                     // on a triangle. Ericson, Real-Time Collision Detection, 5.1.5
  const V ab=b-a,ac=c-a,ap=p-a;const double d1=dot(ab,ap),d2=dot(ac,ap);if(d1<=0 && d2<=0)return a;
  const V bp=p-b;const double d3=dot(ab,bp),d4=dot(ac,bp);if(d3>=0 && d4<=d3)return b;
  const double vc=d1*d4-d3*d2;if(vc<=0 && d1>=0 && d3<=0)return a+ab*(d1/(d1-d3));
  const V cp=p-c;const double d5=dot(ab,cp),d6=dot(ac,cp);if(d6>=0 && d5<=d6)return c;
  const double vb=d5*d2-d1*d6;if(vb<=0 && d2>=0 && d6<=0)return a+ac*(d2/(d2-d6));
  const double va=d3*d6-d5*d4;if(va<=0 && d4-d3>=0 && d5-d6>=0)return b+(c-b)*((d4-d3)/((d4-d3)+(d5-d6)));
  const double w=1/(va+vb+vc);return a+ab*(vb*w)+ac*(vc*w);
 }
 int index(int x,int y,int z)const{return (x*ny+y)*nz+z;}
 static double beyond(V p,V low,V high){auto one=[](double x,double a,double b){return std::max({0.,a-x,x-b});};return norm(V{one(p.x,low.x,high.x),one(p.y,low.y,high.y),one(p.z,low.z,high.z)});}
 int home(V p)const{const int x=int(std::floor((p.x-low.x)/cell)),y=int(std::floor((p.y-low.y)/cell)),z=int(std::floor((p.z-low.z)/cell));return x<0 || y<0 || z<0 || x>=nx || y>=ny || z>=nz?-1:index(x,y,z);}
 // No nearer than this to any metal. 0: within reach, ask near().
 double far(V p)const{const int k=home(p);if(k<0)return beyond(p,low,high)+reach;return off[k]>1?(off[k]-1)*cell+reach:off[k]==1?reach:0;}
 Near near(V p)const{Near o;const int k=home(p);if(k<0 || off[k])return o;double best=reach*reach;
  const float x=float(p.x),y=float(p.y),z=float(p.z);
  for(int i=first[k];i<first[k+1];i+=8){const Eight& e=eights[i/8];const float most=float(std::sqrt(best))+slack;std::int32_t may[8];
   for(int j=0;j<8;j++){const float off=std::abs(e.n[0][j]*x+e.n[1][j]*y+e.n[2][j]*z-e.d[j]),a=x-e.c[0][j],b=y-e.c[1][j],c=z-e.c[2][j],far=e.r[j]+most;may[j]=(off<=most)&(a*a+b*b+c*c<=far*far);}
   for(int j=0;j<8;j++)if(may[j]){const Face& f=faces[list[i+j]];const V q=nearest(p,at(f.a),at(f.b),at(f.c)),d=p-q;const double dd=dot(d,d);if(dd<best){best=dd;o={q,at(f.n),0};}}}
  if(best<reach*reach)o.d=std::sqrt(best);
  return o;}
 // The first metal on the straight way from p to q: where, and the normal of its face on the side of p.
 bool crossing(V p,V q,V& where,V& out)const{
  const V way=q-p;const double l=norm(way);if(l<1e-12)return false;int last=-1;double first_at=2;
  const float px=float(p.x),py=float(p.y),pz=float(p.z),qx=float(q.x),qy=float(q.y),qz=float(q.z),mx=.5f*(px+qx),my=.5f*(py+qy),mz=.5f*(pz+qz),half=float(.5*l)+slack;
  for(double s=0;;s+=.5*reach){if(const double air=l>cell?far(p+way*(std::min(s,l)/l)):0;air>reach)s+=air;const bool end=s>=l;const V on=end?q:p+way*(s/l);const int k=home(on);
   if(k>=0 && !off[k] && k!=last){last=k;
    for(int from=first[k];from<first[k+1];from+=8){const Eight& w=eights[from/8];std::int32_t may[8];
     for(int j=0;j<8;j++){const float u=w.n[0][j]*px+w.n[1][j]*py+w.n[2][j]*pz-w.d[j],v=w.n[0][j]*qx+w.n[1][j]*qy+w.n[2][j]*qz-w.d[j],a=mx-w.c[0][j],b=my-w.c[1][j],c=mz-w.c[2][j],far=w.r[j]+half;
      may[j]=!((u>slack)&(v>slack))&!((u<-slack)&(v<-slack))&(a*a+b*b+c*c<=far*far);}
     for(int i=from;i<from+8;i++){if(!may[i-from])continue;const Face& f=faces[list[i]];const V a=at(f.a),e1=at(f.b)-a,e2=at(f.c)-a,h=cross(way,e2);const double det=dot(e1,h);if(std::abs(det)<1e-20)continue;      // Moeller and Trumbore
     const V t=p-a;const double u=dot(t,h)/det;if(u<-1e-9 || u>1+1e-9)continue;const V r=cross(t,e1);const double v=dot(way,r)/det;if(v<-1e-9 || u+v>1+1e-9)continue;const double x=dot(e2,r)/det;
     if(x>=0 && x<=1 && x<first_at){first_at=x;where=p+way*x;out=at(f.n);if(dot(out,way)>0)out=-out;}}}}
   if(end || first_at*l<=s)break;}
  return first_at<=1;}
 // `corners`: nine numbers for each triangle.
 void build(const float* corners,int n){
  faces.clear();low={1e30,1e30,1e30};high=-low;
  for(int i=0;i<n;i++){Face f;std::copy(corners+9*i,corners+9*i+9,f.a);const V a=at(f.a),b=at(f.b),c=at(f.c),m=cross(b-a,c-a);const double twice=norm(m);if(!(twice>1e-10))continue;f.n[0]=float(m.x/twice);f.n[1]=float(m.y/twice);f.n[2]=float(m.z/twice);
   faces.push_back(f);for(V p:{a,b,c}){low={std::min(low.x,p.x),std::min(low.y,p.y),std::min(low.z,p.z)};high={std::max(high.x,p.x),std::max(high.y,p.y),std::max(high.z,p.z)};}}
  if(faces.empty())return;
  middle=(low+high)*.5;low=low-V{1,1,1}*(1.01*reach);high=high+V{1,1,1}*(1.01*reach);nx=int((high.x-low.x)/cell)+1;ny=int((high.y-low.y)/cell)+1;nz=int((high.z-low.z)/cell)+1;
  const int all=nx*ny*nz;std::vector<std::array<int,2>> in;const double round=.5*cell*std::sqrt(3.)+reach;
  for(int i=0;i<int(faces.size());i++){const Face& f=faces[i];const V a=at(f.a),b=at(f.b),c=at(f.c),m=at(f.n);
   int lo[3],hi[3];const double* l=&low.x;for(int k=0;k<3;k++){const double x=std::min({f.a[k],f.b[k],f.c[k]})-reach,y=std::max({f.a[k],f.b[k],f.c[k]})+reach;lo[k]=std::max(0,int((x-l[k])/cell));hi[k]=int((y-l[k])/cell);}
   hi[0]=std::min(hi[0],nx-1);hi[1]=std::min(hi[1],ny-1);hi[2]=std::min(hi[2],nz-1);
   for(int x=lo[0];x<=hi[0];x++)for(int y=lo[1];y<=hi[1];y++)for(int z=lo[2];z<=hi[2];z++){const V p=low+V{x+.5,y+.5,z+.5}*cell;if(std::abs(dot(p-a,m))>round)continue;const V d=p-nearest(p,a,b,c);if(dot(d,d)<=round*round)in.push_back({index(x,y,z),i});}}
  first.assign(all+1,0);for(const auto& q:in)first[q[0]+1]++;
  for(int i=0;i<all;i++)first[i+1]=first[i]+(first[i+1]+7)/8*8;
  list.assign(first[all],-1);{std::vector<int> put=first;for(const auto& q:in)list[put[q[0]]++]=q[1];}
  eights.resize(list.size()/8);
  for(std::size_t i=0;i<list.size();i++){auto& e=eights[i/8];const int j=int(i%8);if(list[i]<0){for(int k=0;k<3;k++)e.n[k][j]=0,e.c[k][j]=1e9f;e.d[j]=1e9f;e.r[j]=0;continue;}
   const Face& f=faces[list[i]];const V a=at(f.a),b=at(f.b),c=at(f.c),m=(a+b+c)/3,n=at(f.n);const double r=std::sqrt(std::max({dot(a-m,a-m),dot(b-m,b-m),dot(c-m,c-m)}));
   for(int k=0;k<3;k++)e.n[k][j]=f.n[k],e.c[k][j]=float((&m.x)[k]);
   e.d[j]=float(dot(n,m));e.r[j]=float(r)+1e-6f;}
  // The way to the metal in cells, the longest of its three parts: one sweep along each axis and back would not do, so rings.
  off.assign(all,255);std::vector<int> ring,next;for(int i=0;i<all;i++)if(first[i+1]>first[i]){off[i]=0;ring.push_back(i);}
  for(int step=1;step<255 && !ring.empty();step++){next.clear();for(int i:ring){const int z=i%nz,y=i/nz%ny,x=i/nz/ny;
    for(int a=std::max(0,x-1);a<=std::min(nx-1,x+1);a++)for(int b=std::max(0,y-1);b<=std::min(ny-1,y+1);b++)for(int c=std::max(0,z-1);c<=std::min(nz-1,z+1);c++)if(auto& o=off[index(a,b,c)];o==255){o=std::uint8_t(step);next.push_back(index(a,b,c));}}
   ring.swap(next);}
  // The points with which it touches others: its open edges every 3 cm, on something larger than .7 m every 6, and one corner of a triangle in twice that of the rest, the farthest
  // out. What is narrower than that touches with its own points.
  const double fine=norm(high-low)>.7?.06:.03;
  std::map<std::array<int,3>,int> number;std::vector<V> corner;auto name=[&](const float* p){const std::array<int,3> k{int(std::lround(p[0]*2e4)),int(std::lround(p[1]*2e4)),int(std::lround(p[2]*2e4))};const auto [it,fresh]=number.insert({k,int(corner.size())});if(fresh)corner.push_back(at(p));return it->second;};
  std::map<std::array<int,2>,int> edges;for(const auto& f:faces){const int k[3]={name(f.a),name(f.b),name(f.c)};for(int i=0;i<3;i++){const int a=k[i],b=k[(i+1)%3];edges[{std::min(a,b),std::max(a,b)}]++;}}
  std::map<std::array<int,3>,V> kept;auto box=[](V p,double s){return std::array<int,3>{int(std::floor(p.x/s)),int(std::floor(p.y/s)),int(std::floor(p.z/s))};};
  for(const auto& e:edges)if(e.second==1){const V a=corner[e.first[0]],b=corner[e.first[1]];const int m=std::max(1,int(norm(b-a)/fine));for(int i=0;i<=m;i++){const V p=a+(b-a)*(double(i)/m);kept.insert({box(p,fine),p});}}
  std::map<std::array<int,3>,bool> done;for(const auto& q:kept)done[box(q.second,2*fine)]=true;
  std::map<std::array<int,3>,V> rest;for(V p:corner){const auto k=box(p,2*fine);if(done.count(k))continue;const auto [it,fresh]=rest.insert({k,p});if(!fresh && norm(p-middle)>norm(it->second-middle))it->second=p;}
  points.clear();for(const auto& q:kept)points.push_back(q.second);
  for(const auto& q:rest)points.push_back(q.second);
  // Neighbours stand next to each other in the list: by cells of 12 cm, along a curve that does not jump (Morton).
  auto along=[&](V p){std::uint32_t code=0;const int k[3]={int((p.x-low.x)/.12),int((p.y-low.y)/.12),int((p.z-low.z)/.12)};for(int b=0;b<10;b++)for(int i=0;i<3;i++)code|=std::uint32_t(k[i]>>b&1)<<(3*b+i);return code;};
  std::stable_sort(points.begin(),points.end(),[&](V a,V b){return along(a)<along(b);});
 }
};
// The surfaces that are known, by number. They come from a file, and each one is worked out when something first comes near it.
struct Surfaces {
 std::mutex guard;std::string path;std::vector<std::vector<float>> raw;std::vector<std::unique_ptr<const Surface>> all;
 // The file: how many, then for each the count of its triangles and nine numbers for each of them.
 int open(const char* from){
  std::lock_guard<std::mutex> lock(guard);if(path==from)return int(raw.size());
  if(!path.empty())return -1;                           // what is in use stays
  std::FILE* f=std::fopen(from,"rb");if(!f)return -1;std::int32_t n=0;bool good=std::fread(&n,4,1,f)==1 && n>=0 && n<10000;std::vector<std::vector<float>> got;
  for(int i=0;i<n && good;i++){std::int32_t m=0;good=std::fread(&m,4,1,f)==1 && m>=0 && m<5000000;if(!good)break;got.emplace_back(std::size_t(m)*9);good=std::fread(got.back().data(),4,got.back().size(),f)==got.back().size();for(float x:got.back())good=good && std::abs(x)<100;}
  std::fclose(f);if(!good)return -1;raw.swap(got);all.resize(raw.size());path=from;return n;}
 const Surface* get(int k){
  std::lock_guard<std::mutex> lock(guard);if(k<0 || k>=int(raw.size()))return nullptr;
  if(!all[k]){auto s=std::make_unique<Surface>();s->build(raw[k].data(),int(raw[k].size()/9));all[k]=std::move(s);}
  return all[k].get();}
 // Many of them at once, side by side. The first who needs these surfaces has a few hundred to work out.
 void ready(std::vector<int> ks){
  std::sort(ks.begin(),ks.end());ks.erase(std::unique(ks.begin(),ks.end()),ks.end());
  {std::lock_guard<std::mutex> lock(guard);ks.erase(std::remove_if(ks.begin(),ks.end(),[&](int k){return k<0 || k>=int(raw.size()) || all[k];}),ks.end());}
  if(ks.empty())return;
  std::vector<std::unique_ptr<const Surface>> made(ks.size());
  crew().run(int(ks.size()),1,[&](int i){auto s=std::make_unique<Surface>();s->build(raw[ks[i]].data(),int(raw[ks[i]].size()/9));made[i]=std::move(s);});
  std::lock_guard<std::mutex> lock(guard);for(std::size_t i=0;i<ks.size();i++)if(!all[ks[i]])all[ks[i]]=std::move(made[i]);}
};
inline Surfaces& surfaces(){static Surfaces s;return s;}
} // namespace phys
