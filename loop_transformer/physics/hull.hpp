#pragma once
#include <array>
#include <stdexcept>
#include "panel.hpp"
// The flow about a closed shape near the ground, and what its pressure does to every region of the shape. SI units. Nothing here knows what
// the shape is. Laws and sources: LAWS-panel.md.
namespace phys {
// One curved cell of the surface. Its area vector is exact for its four corners (half the cross product of the diagonals), so the areas of a closed
// shape cancel for any number of cells.
struct Cell {
 V corner[4],at,out;double area=0;static constexpr int parts=3;double share[parts]{};int region[parts]{-1,-1,-1};      // up to three regions share a cell; nothing is felt on the rest of it
 V point(double u,double v)const{return corner[0]*((1-u)*(1-v))+corner[1]*(u*(1-v))+corner[2]*(u*v)+corner[3]*((1-u)*v);}
 void close(){at=point(.5,.5);const V n=cross(corner[2]-corner[0],corner[3]-corner[1])*.5;area=norm(n);out=area>1e-12?n/area:V{0,1,0};}
};
// Pressure coefficient on the skin where it faces `out`. `along`: direction of the undisturbed stream (unit vector), `local`: the velocity that the
// shape makes at this place for that stream. The air runs along the skin with the tangential part of it. On the lee it leaves the skin where that
// falls away by more than 20 degrees, and leaves the pressure of a wake. `slender`: height over length.
inline double skin_pressure(double slender,V out,V along,V local){
 const double lee=dot(out,along);const V run=local-out*dot(local,out);double p=1-dot(run,run);
 if(lee>0){const double left=ease(lee/.35);p=std::min(p,BASE_PRESSURE*left+p*(1-left));}
 // A stream from the side meets the whole shape as a low wing on its edge (Jones: half pi times height over length, per radian).
 const double side=out.x*along.x;p-=.5*3.14159265358979*slender*side*(side>0?1-ease(lee/.7):1);
 return std::clamp(p,-1.5,1.);
}
// Potential flow about the shape: every cell is a source just strong enough that no air passes through it (Hess and Smith). The ground and the plane
// x = 0 mirror them, so one half is given. Cells that face back are left open: a wake as thick as the shape leaves there.
struct Hull {
 std::vector<Cell> cells;           // the given half, then its mirror image in the same order
 std::vector<M> flow;               // velocity at the middle of each cell for a stream of 1 m/s along each axis, as the columns of a matrix
 std::vector<V> strength;           // of the given half, for each axis
 double slender=0;int half=0;static constexpr int FINE=3;
 static V source(V d,double area){const double r2=std::max(dot(d,d),area/3.14159265358979);return d*(area/(4*3.14159265358979*r2*std::sqrt(r2)));}
 static V over(V a){return {-a.x,a.y,a.z};}      // mirrored in the middle plane
 static V under(V a){return {a.x,-a.y,a.z};}     // mirrored in the ground
 // Velocity at a place from one cell of strength one, without its images: in more pieces the closer it is.
 static V pull(V place,const Cell& c){
  const V d=place-c.at;const double far=dot(d,d)/std::max(1e-9,c.area);if(far>16)return source(d,c.area);
  const int n=far>4?2:6;V sum{};for(int i=0;i<n;i++)for(int j=0;j<n;j++)sum+=source(place-c.point((i+.5)/n,(j+.5)/n),c.area/(n*n));return sum;}
 // How far a cell is open to the wake, by how much it faces back: not at all up to 30 degrees, wholly from 60 on.
 static double open(const Cell& c){return ease((-c.out.z-.5)/.366);}
 // Velocity at a place outside, from cell `j` and its images. `self`: the place is the middle of that very cell.
 void images(V place,int j,bool self,V& even,V& odd)const{
  const Cell& c=cells[j];const V a=(self?c.out*.5:pull(place,c))+under(pull(under(place),c)),b=over(pull(over(place),c))+under(over(pull(under(over(place)),c)));even=a+b;odd=a-b;}
 // Solves A x = b for an n x n matrix by rows, by GMRES (Saad and Schultz, 1986). The diagonal is a half, the rest is smooth, so few steps are enough.
 static std::vector<double> solve(const std::vector<float>& A,const std::vector<double>& b){
  const int n=int(b.size()),most=std::min(n,200);auto dots=[n](const auto* x,const double* y){double s[4]{};int i=0;for(;i+3<n;i+=4)for(int k=0;k<4;k++)s[k]+=x[i+k]*y[i+k];for(;i<n;i++)s[0]+=x[i]*y[i];return s[0]+s[1]+s[2]+s[3];};
  std::vector<std::vector<double>> Q,H;std::vector<double> c,s,g,x(n);const double size=std::sqrt(dots(b.data(),b.data()));if(size<1e-14)return x;
  Q.push_back(b);for(double& v:Q[0])v/=size;g.push_back(size);int m=0;
  for(;m<most && std::abs(g[m])>1e-6*size;m++){
   std::vector<double> w(n);for(int i=0;i<n;i++)w[i]=dots(&A[std::size_t(i)*n],Q[m].data());
   std::vector<double> h(m+2);for(int turn=0;turn<2;turn++)for(int k=0;k<=m;k++){const double d=dots(w.data(),Q[k].data());h[k]+=d;for(int i=0;i<n;i++)w[i]-=d*Q[k][i];}
   h[m+1]=std::sqrt(dots(w.data(),w.data()));if(h[m+1]>1e-14)for(double& v:w)v/=h[m+1];Q.push_back(std::move(w));
   for(int k=0;k<m;k++){const double a=c[k]*h[k]+s[k]*h[k+1];h[k+1]=-s[k]*h[k]+c[k]*h[k+1];h[k]=a;}
   const double r=std::hypot(h[m],h[m+1]);if(r<1e-14)break;c.push_back(h[m]/r);s.push_back(h[m+1]/r);h[m]=r;g.push_back(-s[m]*g[m]);g[m]*=c[m];H.push_back(std::move(h));}
  if(!(std::abs(g[m])<1e-4*size))throw std::invalid_argument("no flow about this shape");
  std::vector<double> y(m);for(int i=m-1;i>=0;i--){double v=g[i];for(int k=i+1;k<m;k++)v-=H[k][i]*y[k];y[i]=v/H[i][i];}
  for(int k=0;k<m;k++)for(int i=0;i<n;i++)x[i]+=y[k]*Q[k][i];
  return x;
 }
 // `given`: the cells of the half with x > 0.
 void build(std::vector<Cell> given,double height,double length){
  slender=height/std::max(.1,length);cells=std::move(given);half=int(cells.size());for(auto& c:cells)c.close();
  std::vector<int> shut;for(int i=0;i<half;i++)if(open(cells[i])<1 && cells[i].area>1e-9)shut.push_back(i);
  const int n=int(shut.size());std::vector<float> even(std::size_t(n)*n),odd(std::size_t(n)*n);std::vector<double> x(n),y(n),z(n);
  for(int i=0;i<n;i++){const Cell& a=cells[shut[i]];const double wall=1-open(a);
   for(int j=0;j<n;j++){V e,o;const Cell& c=cells[shut[j]];const V d=a.at-c.at,g=a.at-under(c.at);
    // The mean over the cell where the other one, or its image in the ground, lies close: in a thin gap air would leak through between the middles.
    if(std::min(dot(d,d),dot(g,g))<9*(a.area+c.area)){V e1,o1;for(int p=0;p<FINE;p++)for(int q=0;q<FINE;q++){images(a.point((p+.5)/FINE,(q+.5)/FINE),shut[j],i==j,e1,o1);e+=e1/(FINE*FINE);o+=o1/(FINE*FINE);}}
    else images(a.at,shut[j],i==j,e,o);
    even[std::size_t(i)*n+j]=float(wall*dot(a.out,e)+(i==j?.5*(1-wall):0));odd[std::size_t(i)*n+j]=float(wall*dot(a.out,o)+(i==j?.5*(1-wall):0));}
   x[i]=-a.out.x*wall;y[i]=-a.out.y*wall;z[i]=-a.out.z*wall;}
  x=solve(odd,x);y=solve(even,y);z=solve(even,z);strength.assign(half,{});for(int i=0;i<n;i++)strength[shut[i]]={x[i],y[i],z[i]};
  flow.resize(2*half);for(int i=0;i<half;i++)flow[i]=stream(cells[i].at,i);
  // The mirror image: a stream along x changes its sign there.
  cells.reserve(2*half);for(int i=0;i<half;i++){Cell c=cells[i];for(V& p:c.corner)p=over(p);std::swap(c.corner[1],c.corner[3]);c.close();cells.push_back(c);
   const M& m=flow[i];flow[half+i]={-over(m.x),over(m.y),over(m.z)};}
 }
 // For a stream of 1 m/s along each axis, at any place outside. `own`: the cell of which it is the middle.
 M stream(V place,int own=-1)const{
  M m{{1,0,0},{0,1,0},{0,0,1}};
  for(int j=0;j<half;j++){const V& s=strength[j];if(s.x==0 && s.y==0 && s.z==0 && j!=own)continue;
   V e,o;images(place,j,j==own,e,o);m.x+=o*s.x;m.y+=e*s.y;m.z+=e*s.z;}
  return m;}
 // The cell next to a place.
 int nearest(V place)const{int best=0;double d=1e30;for(int i=0;i<int(cells.size());i++)if(cells[i].area>1e-9){const V a=place-cells[i].at;if(dot(a,a)<d){d=dot(a,a);best=i;}}return best;}
};
// What the pressure does to each region, for every direction of the stream: the integral of the pressure over the cells, worked out once.
struct Skin {
 static constexpr int turns=72,tilts=36,width=8;      // steps of 5 degrees round and up; force 3, moment 3 about the middle of the region, mean pressure
 struct Region {V at{},face{};double area=0,span=0,chord=0;M rub{{0,0,0},{0,0,0},{0,0,0}};int first=0;};      // middle, sum of the area vectors, sum of the areas; `rub` turns the stream into what runs along the skin, times area
 Hull hull;std::vector<Region> regions;std::vector<float> table,pushed;
 // Speed in the gap under the shape for a stream of 1 m/s along -z, the mean over its width, from its back end to its front; the speed at which it comes in at the edges, and the mean pressure at the foot
 // of its front, which a flat lip there feels.
 // `under` holds for the shape as it is given, level; `lean` is what changes when its front and back end stand at `heights` above the ground.
 static constexpr int steps=4;static constexpr double heights[steps]={SOLVED_GAP,2*SOLVED_GAP,4*SOLVED_GAP,8*SOLVED_GAP};
 static constexpr int marks=97;float lean[steps][steps][2][marks]{};double under[marks]{},aside[marks]{},back=0,front=1,foot=1;
 double below(const double* profile,double z)const{const double a=std::clamp((z-back)/(front-back),0.,1.)*(marks-1);const int i=std::min(marks-2,int(a));return profile[i]+(profile[i+1]-profile[i])*(a-i);}
 struct Tilt {double w[steps*steps];};       // weights of the heights, front times back
 // The curve of the third degree through the four heights, over their logarithm.
 static Tilt tilt(double ahead,double behind){
  double w[2][steps];const double h[]={ahead,behind};
  for(int i=0;i<2;i++){const double a=std::clamp(std::log(std::max(1e-6,h[i])/heights[0])/std::log(2.),0.,steps-1.);for(int k=0;k<steps;k++){w[i][k]=1;for(int m=0;m<steps;m++)if(m!=k)w[i][k]*=(a-m)/(k-m);}}
  Tilt t{};for(int f=0;f<steps;f++)for(int r=0;r<steps;r++)t.w[f*steps+r]=w[0][f]*w[1][r];return t;}
 struct Look {int at[4];double w[4];};
 Look look(V along)const{
  const double pi=3.14159265358979,a=std::atan2(along.x,-along.z)/(2*pi)*turns+turns,b=(std::asin(std::clamp(along.y,-1.,1.))/pi+.5)*tilts;
  const int i=int(a),j=std::clamp(int(b),0,tilts-1);const double u=a-i,v=b-j;const int n=int(regions.size())*width;auto at=[&](int x,int y){return (y*turns+x%turns)*n;};
  return {{at(i,j),at(i+1,j),at(i,j+1),at(i+1,j+1)},{(1-u)*(1-v),u*(1-v),(1-u)*v,u*v}};}
 // Per dynamic pressure of the stream: force m^2, moment m^3, mean pressure coefficient.
 struct Load {V force,moment;double pressure;};
 Load read(int region,const Look& l)const{
  double r[width]{};for(int k=0;k<4;k++){const float* p=&table[l.at[k]+region*width];const double w=l.w[k];for(int c=0;c<width;c++)r[c]+=w*p[c];}
  return {{r[0],r[1],r[2]},{r[3],r[4],r[5]},r[6]};}
 // Speed along and at the edges below a hull whose underside stands `ahead` and `behind` above the ground at its ends: the mean over the width.
 void profile(const Hull& h,double ahead,double behind,double half,double* along,double* edge)const{
  const V go{0,0,-1};constexpr int points=8;
  for(int i=0;i<marks;i++){const double a=double(i)/(marks-1),z=back+(front-back)*a,y=.5*(behind+(ahead-behind)*a);double sum=0;for(int k=0;k<points;k++)sum-=(h.stream({(k+.5)/points*half,y,z})*go).z;
   along[i]=std::max(.1,sum/points);edge[i]=-(h.stream({half,y,z})*go).x;}
  // The theory of a gap holds for changes slower than its half width. A mean over a quarter of that also takes out the single cells.
  for(double* a:{along,edge}){double was[marks];std::copy(a,a+marks,was);for(int i=0;i<marks;i++){double sum=0,all=0;for(int k=0;k<marks;k++){const double d=(k-i)*(front-back)/(marks-1)/(.25*half),w=std::exp(-.5*d*d);sum+=w*was[k];all+=w;}a[i]=sum/all;}}
 }
 // The same shape on fewer cells, `floor` high and level, pitched and raised: only the changes are used, so that the coarse cells matter little.
 void pitch(const std::vector<Cell>& given,double height,double length,double floor,double half){
  double level[2][marks],now[2][marks];
  for(int k=-1;k<steps*steps;k++){const double f=k<0?floor:heights[k/steps],r=k<0?floor:heights[k%steps];auto cells=given;
   for(auto& c:cells)for(V& p:c.corner)p.y+=r+(f-r)*(p.z-back)/(front-back)-floor;
   Hull h;h.build(std::move(cells),height,length);auto* to=k<0?level:now;profile(h,f,r,half,to[0],to[1]);
   if(k>=0)for(int b=0;b<2;b++)for(int i=0;i<marks;i++)lean[k/steps][k%steps][b][i]=float(now[b][i]-level[b][i]);}
 }
 // The part of a region on which the stream pushes inwards: what a hole there lets in. Force m^2, sum of its area vectors, its area, and pressure times area.
 struct Push {V force,face;double area,load;};
 Push push(int region,const Look& l)const{
  double r[width]{};for(int k=0;k<4;k++){const float* p=&pushed[l.at[k]+region*width];for(int c=0;c<width;c++)r[c]+=l.w[k]*p[c];}
  return {{r[0],r[1],r[2]},{r[3],r[4],r[5]},r[6],r[7]};}
 // `floor`: height of the flat underside, `half`: half the width of the gap below it.
 void build(Hull shape,int count,double floor,double half){
  hull=std::move(shape);regions.assign(count,{});const int n=int(hull.cells.size());
  for(const auto& c:hull.cells)for(int s=0;s<Cell::parts;s++)if(c.share[s]>0){Region& r=regions[c.region[s]];const double a=c.area*c.share[s];r.area+=a;r.at+=c.at*a;r.face+=c.out*a;
   r.rub.x+=(V{1,0,0}-c.out*c.out.x)*a;r.rub.y+=(V{0,1,0}-c.out*c.out.y)*a;r.rub.z+=(V{0,0,1}-c.out*c.out.z)*a;}
  for(auto& r:regions)if(r.area>0)r.at=r.at/r.area;
  // The flat panel that a region is once it has come loose: its area vector, spread like the region.
  for(int k=0;k<count;k++){Region& r=regions[k];const double a=norm(r.face);if(a<1e-9)continue;const V out=r.face/a,ahead=lead(out),side=cross(out,ahead);double x=0,y=0;
   for(const auto& c:hull.cells)for(int s=0;s<Cell::parts;s++)if(c.region[s]==k){const V d=c.at-r.at;x+=c.area*c.share[s]*dot(d,side)*dot(d,side);y+=c.area*c.share[s]*dot(d,ahead)*dot(d,ahead);}
   const double shape=std::sqrt(std::max(1e-9,x)/std::max(1e-9,y));r.span=std::sqrt(a*shape);r.chord=std::sqrt(a/shape);}
  const V ahead{0,0,-1};back=1e9;front=-1e9;for(const auto& c:hull.cells)for(const V& p:c.corner)if(p.y<floor+.02){back=std::min(back,p.z);front=std::max(front,p.z);}
  if(!(front>back))throw std::invalid_argument("the shape has no underside at that height");
  profile(hull,floor,floor,half,under,aside);
  double sum=0,weight=0;for(int i=0;i<n;i++){const Cell& c=hull.cells[i];const double w=std::max(0.,c.out.z)*c.area*std::max(0.,1-std::abs(c.at.y-floor)/.2)*(c.at.z>0);
   if(w>0 && c.region[0]>=0){sum+=w*skin_pressure(hull.slender,c.out,ahead,hull.flow[i]*ahead);weight+=w;}}
  if(weight>0)foot=sum/weight;
  table.assign(std::size_t(turns)*(tilts+1)*count*width,0);pushed=table;const double pi=3.14159265358979;
  for(int b=0;b<=tilts;b++)for(int a=0;a<turns;a++){
   const double up=(b/double(tilts)-.5)*pi,turn=2*pi*a/turns;const V along{std::cos(up)*std::sin(turn),std::sin(up),-std::cos(up)*std::cos(turn)};
   std::vector<Load> sum(count,Load{{},{},0});
   for(int i=0;i<n;i++){const Cell& c=hull.cells[i];if(c.region[0]<0)continue;const double p=skin_pressure(hull.slender,c.out,along,hull.flow[i]*along);
    for(int s=0;s<Cell::parts;s++)if(c.share[s]>0){const double A=c.area*c.share[s];const V f=c.out*(-p*A);Load& l=sum[c.region[s]];l.force+=f;l.moment+=cross(c.at-regions[c.region[s]].at,f);l.pressure+=p*A;
     if(p>0){float* t=&pushed[(std::size_t(b)*turns+a)*count*width+c.region[s]*width];const double v[]={f.x,f.y,f.z,c.out.x*A,c.out.y*A,c.out.z*A,A,p*A};for(int j=0;j<width;j++)t[j]+=float(v[j]);}}}
   for(int k=0;k<count;k++){float* t=&table[(std::size_t(b)*turns+a)*count*width+k*width];const Load& l=sum[k];
    const double v[]={l.force.x,l.force.y,l.force.z,l.moment.x,l.moment.y,l.moment.z,regions[k].area>0?l.pressure/regions[k].area:0};for(int c=0;c<7;c++)t[c]=float(v[c]);}}
 }
 // The direction in a face that points most ahead; up on one that faces ahead or back.
 static V lead(V out){const V a=std::abs(out.z)<.99?V{0,0,1}-out*out.z:V{0,1,0}-out*out.y;return unit(a);}
};
}
