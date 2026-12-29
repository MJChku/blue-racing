#pragma once
#include <algorithm>
#include <cmath>
#include <vector>
#include "motion.hpp"
// Solid shapes that can be touched, a hand that closes round them, and what the muscles of a person can do. SI units.
namespace grasp {
using namespace phys;
struct Pose {V x{};Q q{};V at(V p)const{return x+basis(q)*p;}V turn(V d)const{return basis(q)*d;}V back(V p)const{return transpose(basis(q))*(p-x);}};
inline Pose operator*(const Pose& a,const Pose& b){return {a.at(b.x),normalized(a.q*b.q)};}
inline Pose inverse(const Pose& a){const Q c=conj(a.q);return {-(basis(c)*a.x),c};}
inline Q quaternion(const M& m){                       // of a rotation matrix (Shepperd)
 const double t=m.x.x+m.y.y+m.z.z;
 if(t>0){const double s=2*std::sqrt(t+1);return normalized({.25*s,(m.y.z-m.z.y)/s,(m.z.x-m.x.z)/s,(m.x.y-m.y.x)/s});}
 if(m.x.x>m.y.y && m.x.x>m.z.z){const double s=2*std::sqrt(1+m.x.x-m.y.y-m.z.z);return normalized({(m.y.z-m.z.y)/s,.25*s,(m.y.x+m.x.y)/s,(m.z.x+m.x.z)/s});}
 if(m.y.y>m.z.z){const double s=2*std::sqrt(1+m.y.y-m.x.x-m.z.z);return normalized({(m.z.x-m.x.z)/s,(m.y.x+m.x.y)/s,.25*s,(m.z.y+m.y.z)/s});}
 const double s=2*std::sqrt(1+m.z.z-m.x.x-m.y.y);return normalized({(m.x.y-m.y.x)/s,(m.z.x+m.x.z)/s,(m.z.y+m.y.z)/s,.25*s});
}
inline V across(V n){return unit(std::abs(n.y)<.9?cross(n,V{0,1,0}):cross(n,V{1,0,0}));}
inline Q frame_yz(V y,V z){y=unit(y);z=unit(z-y*dot(z,y));return quaternion({cross(y,z),y,z});}      // the turn that brings y and z there
inline double turn_between(Q a,Q b){const Q d=conj(a)*b;return 2*std::atan2(std::sqrt(d.x*d.x+d.y*d.y+d.z*d.z),std::abs(d.w));}
inline Q part_way(Q a,Q b,double t){                    // slerp
 double c=a.w*b.w+a.x*b.x+a.y*b.y+a.z*b.z;if(c<0){b={-b.w,-b.x,-b.y,-b.z};c=-c;}
 double p=1-t,s=t;if(c<.9995){const double o=std::acos(c),n=std::sin(o);p=std::sin(p*o)/n;s=std::sin(s*o)/n;}
 return normalized({a.w*p+b.w*s,a.x*p+b.x*s,a.y*p+b.y*s,a.z*p+b.z*s});
}
inline double joined(double a,double b,double c){return std::sqrt(std::max(a,0.)*std::max(a,0.)+std::max(b,0.)*std::max(b,0.)+std::max(c,0.)*std::max(c,0.))+std::min(std::max({a,b,c}),0.);}

// One piece of a drawn part: a box, a bar or tube about its y, or a bar with round ends from `at` along y. As numbers in parts/solids.py `form`.
struct Form {
 enum Kind {box,round,rod};int kind=box;V at{};M R{};V h{};double inner=0,sector=pi,hole=0,far=0;M T{};      // T: R turned back
 V middle()const{return kind==rod?at+R.y*(.5*h.y):at;}
 void ready(){T=transpose(R);far=kind==box?norm(h):kind==round?std::hypot(h.x,h.y):.5*h.y+h.x;}
 double gap(V p)const{                                // distance to the metal, negative inside
  const V q=T*(p-at);
  if(kind==box){const double d=joined(std::abs(q.x)-h.x,std::abs(q.y)-h.y,std::abs(q.z)-h.z);return hole>0?std::max(d,hole-std::hypot(q.y,q.z)):d;}
  if(kind==rod){const double t=std::clamp(q.y,0.,h.y);return norm(q-V{0,t,0})-h.x;}
  const double s=std::hypot(q.x,q.z),r=inner>0?std::max(s-h.x,inner-s):s-h.x;
  return joined(std::abs(q.y)-h.y,r,sector<3.14?(std::abs(std::atan2(q.x,q.z))-sector)*s:-1e9);
 }
 // Never more than gap() gives, and between two points it changes by no more than the way from one to the other: what is so far away at the middle of a cell is far from all of it.
 double low(V p)const{const V q=T*(p-at);
  if(kind==box)return joined(std::abs(q.x)-h.x,std::abs(q.y)-h.y,std::abs(q.z)-h.z);
  if(kind==rod){const double t=std::clamp(q.y,0.,h.y);return norm(q-V{0,t,0})-h.x;}
  const double s=std::hypot(q.x,q.z);return joined(std::abs(q.y)-h.y,inner>0?std::max(s-h.x,inner-s):s-h.x,-1e9);}
 template<class F> void skin(double step,F put)const{  // points all over it
  auto grid=[&](double a){return std::max(1,int(std::ceil(2*a/step)));};
  if(kind==box){for(int k=0;k<3;k++){const double u=k==0?h.y:h.x,v=k==2?h.y:h.z,w=k==0?h.x:k==1?h.y:h.z;const int n=grid(u),m=grid(v);
    for(int i=0;i<=n;i++)for(int j=0;j<=m;j++)for(double s:{-w,w}){const double a=(2.*i/n-1)*u,b=(2.*j/m-1)*v;put(at+R*(k==0?V{s,a,b}:k==1?V{a,s,b}:V{a,b,s}));}}return;}
  const double lo=kind==rod?0:-h.y,span=kind==rod?h.y:2*h.y;const int n=std::max(1,int(std::ceil(span/step)));
  for(double r:{h.x,inner}){if(r<=0)continue;const int m=std::clamp(int(std::ceil(2*sector*r/step)),6,96);
   for(int i=0;i<=n;i++)for(int j=0;j<=m;j++){const double a=(2.*j/m-1)*sector;put(at+R*V{r*std::sin(a),lo+span*i/n,r*std::cos(a)});}}
  if(kind==round)for(double r=inner+.5*step;r<h.x;r+=step){const int m=std::clamp(int(std::ceil(2*sector*r/step)),4,96);for(int j=0;j<m;j++)for(double s:{-h.y,h.y}){const double a=(2.*j/m-1)*sector;put(at+R*V{r*std::sin(a),s,r*std::cos(a)});}}
 }
};
// A thin panel as points on its surface, found through a grid.
struct Cloud {
 double cell=.03,thick=.004;V lo{};int n[3]{};std::vector<int> head;std::vector<V> p;std::vector<double> x,y,z;std::vector<unsigned char> air;      // air: how many cells away the nearest cell with a point is, in quarters
 void build(std::vector<V> points){p=std::move(points);if(p.empty())return;V hi=p[0];lo=p[0];for(V q:p){lo={std::min(lo.x,q.x),std::min(lo.y,q.y),std::min(lo.z,q.z)};hi={std::max(hi.x,q.x),std::max(hi.y,q.y),std::max(hi.z,q.z)};}
  n[0]=int((hi.x-lo.x)/cell)+1;n[1]=int((hi.y-lo.y)/cell)+1;n[2]=int((hi.z-lo.z)/cell)+1;const std::size_t cells=std::size_t(n[0])*n[1]*n[2];head.assign(cells+1,0);
  // The points cell after cell, in rows of numbers: those of cell c are head[c] to head[c+1], and cells above each other follow each other.
  std::vector<int> in(p.size()),next;for(std::size_t i=0;i<p.size();i++){in[i]=at(int((p[i].x-lo.x)/cell),int((p[i].y-lo.y)/cell),int((p[i].z-lo.z)/cell));head[in[i]+1]++;}
  for(std::size_t c=0;c<cells;c++)head[c+1]+=head[c];
  next=head;x.resize(p.size());y=z=x;for(std::size_t i=0;i<p.size();i++){const int k=next[in[i]]++;x[k]=p[i].x;y[k]=p[i].y;z[k]=p[i].z;}
  // Two passes over the grid pass the distance on from cell to cell (chamfer distance 1, 1.41, 1.73).
  std::vector<float> d(cells);for(std::size_t i=0;i<d.size();i++)d[i]=head[i+1]>head[i]?0.f:1e6f;
  for(int s:{1,-1})for(int x=s>0?0:n[0]-1;x>=0&&x<n[0];x+=s)for(int y=s>0?0:n[1]-1;y>=0&&y<n[1];y+=s)for(int z=s>0?0:n[2]-1;z>=0&&z<n[2];z+=s){float& b=d[at(x,y,z)];
    for(int i=-1;i<=0;i++)for(int j=-1;j<=1;j++)for(int k=-1;k<=1;k++){if(i==0&&(j>0||(j==0&&k>=0)))continue;const int u=x+s*i,v=y+s*j,w=z+s*k;if(u<0||v<0||w<0||u>=n[0]||v>=n[1]||w>=n[2])continue;b=std::min(b,d[at(u,v,w)]+std::sqrt(float(i*i+j*j+k*k)));}}
  air.resize(d.size());for(std::size_t i=0;i<d.size();i++)air[i]=static_cast<unsigned char>(std::min(255.f,d[i]*4));}
 int at(int x,int y,int z)const{return (x*n[1]+y)*n[2]+z;}
 // Exact to one cell, further away from the grid: never more than there is, and short of it by a cell at most. What is `within` or more may come out as anything that is no less.
 double gap(V q,double within=9)const{
  {const V m{std::clamp(q.x,lo.x,lo.x+(n[0]-.01)*cell),std::clamp(q.y,lo.y,lo.y+(n[1]-.01)*cell),std::clamp(q.z,lo.z,lo.z+(n[2]-.01)*cell)};const double a=air[at(int((m.x-lo.x)/cell),int((m.y-lo.y)/cell),int((m.z-lo.z)/cell))]*.25*cell-1.2*cell,b=norm(q-m);if(std::max(a,b)>cell)return std::max(a,b)-thick;}
  const double full=cell*cell,most=std::max(0.,within+thick)+1e-9;double best=std::min(full,most*most);
  const int c[3]={int(std::floor((q.x-lo.x)/cell)),int(std::floor((q.y-lo.y)/cell)),int(std::floor((q.z-lo.z)/cell))};const int z0=std::max(0,c[2]-1),z1=std::min(n[2]-1,c[2]+1);if(z0>z1)return std::sqrt(best)-thick;
  // How far the columns before and behind are, squared and a little less, so that no point is left out by rounding.
  const double ex=q.x-(lo.x+c[0]*cell),ey=q.y-(lo.y+c[1]*cell);const auto away=[&](double e,int k){const double d=k<0?e:k>0?cell-e:0;return d>1e-9?(d-1e-9)*(d-1e-9):0.;};
  static constexpr int order[9][2]={{0,0},{0,-1},{0,1},{-1,0},{1,0},{-1,-1},{-1,1},{1,-1},{1,1}};
  for(const auto& o:order){const int u=c[0]+o[0],v=c[1]+o[1];if(u<0||v<0||u>=n[0]||v>=n[1]||away(ex,o[0])+away(ey,o[1])>=best)continue;
   int i=head[at(u,v,z0)];const int e=head[at(u,v,z1)+1];double m[4]={best,best,best,best};
   for(;i+4<=e;i+=4)for(int k=0;k<4;k++){const double dx=x[i+k]-q.x,dy=y[i+k]-q.y,dz=z[i+k]-q.z,d=dx*dx+dy*dy+dz*dz;m[k]=d<m[k]?d:m[k];}
   for(;i<e;i++){const double dx=x[i]-q.x,dy=y[i]-q.y,dz=z[i]-q.z,d=dx*dx+dy*dy+dz*dz;m[0]=d<m[0]?d:m[0];}
   best=std::min({m[0],m[1],m[2],m[3]});}
  return std::sqrt(best)-thick;}
};

// ---------- a hand ----------
// Its frame: the origin in the middle of the palm, y towards the fingers, z out of the palm, x to the thumb on the right hand; the left one is its mirror.
// Lengths of a man's gloved hand, 50th percentile (DIN 33402-2), with 2 mm of glove.
struct Finger {V base;double l[3],r;};
constexpr double PALM=.014,WRIST=.058;                // half the thickness of the palm, and from its middle to the wrist, m
inline const Finger* fingers(){static const Finger f[5]={{{.030,-.022,.010},{.044,.033,.028},.0115},{{.031,.044,0},{.045,.027,.023},.0098},{{.010,.048,0},{.050,.031,.024},.0100},{{-.011,.045,0},{.046,.029,.024},.0096},{{-.031,.038,0},{.036,.022,.021},.0086}};return f;}
struct Grip {double bend[5][3]{};double across=0,spread=0;};   // seventeen numbers; `across`: how far the thumb goes over the palm, -1 flat beside it, 0 half raised, 1 opposite to the fingers
struct Lane {V a,b;double r;};
// Joints and tip of finger k; `pad` is where the pad of the last bone looks. Stretch: the way that a finger points when it is straight, and the way it bends.
struct Stretch {V along,over,side;};
inline Stretch stretch(int k,double across,double spread){
 static const double slant[5]={0,.06,0,-.05,-.12},apart[5]={0,-.20,0,.20,.40};V along,o;
 if(k){const double s=apart[k]*spread;const V u=unit(V{slant[k],1,0});along={u.x*std::cos(s)-u.y*std::sin(s),u.x*std::sin(s)+u.y*std::cos(s),0};o={0,0,1};}
 else{const V a0=unit(V{.62,.66,.42}),a1=unit(V{.40,.36,.84}),o0=unit(V{-.80,.10,.60}),o1=unit(V{-.75,.62,-.10});along=unit(a0+(a1-a0)*across);o=unit(o0+(o1-o0)*across);}
 const V over=unit(o-along*dot(o,along));return {along,over,cross(along,over)};}
inline void bones(int k,const Stretch& w,const double* b,V out[4],V* pad=nullptr){
 const Finger& f=fingers()[k];out[0]=f.base;double a=0;V u;for(int j=0;j<3;j++){a+=b[j];u=w.along*std::cos(a)+w.over*std::sin(a);out[j+1]=out[j]+u*f.l[j];}
 if(pad)*pad=cross(w.side,u);}
inline void bones(int k,const double* b,double across,double spread,V out[4],V* pad=nullptr){bones(k,stretch(k,across,spread),b,out,pad);}
inline double off_lanes(const std::vector<Lane>& l,V q){double g=1e9;for(const auto& s:l){const V u=s.b-s.a;const double t=std::clamp(dot(q-s.a,u)/dot(u,u),0.,1.);g=std::min(g,norm(q-s.a-u*t)-s.r);}return g;}
// Below, `gap(p,need)` may answer anything not below `need` when the gap is not below it: only what is nearer than that is asked for.
template<class F> int close_one(int k,F gap,const double* top,const double* from,double most,double across,double spread,double* b){
 bool stop[3]{};int touch=-1;const double r=fingers()[k].r;const Stretch way=stretch(k,across,spread);for(int j=0;j<3;j++)b[j]=from[j];
 for(double c=0;c<=most&&!(stop[0]&&stop[1]&&stop[2]);c+=.02){double n[3];for(int j=0;j<3;j++)n[j]=stop[j]?b[j]:from[j]+(top[j]-from[j])*c;V p[4];bones(k,way,n,p);
  int hit=-1;for(int j=2;j>=0&&hit<0;j--)for(double t:{.35,.7,1.})if(gap(p[j]+(p[j+1]-p[j])*t,r)<r-.0015){hit=j;break;}if(hit>=0){touch=std::max(touch,hit);for(int j=0;j<=hit;j++)stop[j]=true;continue;}for(int j=0;j<3;j++)b[j]=n[j];}
 return touch;}
// The bends that bring the pad of finger k onto the thing beside `middle`, no bone through it. Gives how far the thumb goes across.
// `own`: the thing that the pad shall touch; `feel`: that and all else that no bone may enter.
// `run(n,f)` calls f(0) to f(n-1), in any order or at the same time.
struct InOrder {template<class G> void operator()(int n,G f)const{for(int i=0;i<n;i++)f(i);}};
template<class O,class F,class R=InOrder> double look(int k,O own,F feel,V middle,std::vector<double> list,double spread,double* out,R run={}){
 const double r=fingers()[k].r;double best=1e9,m[2]={k?.7:.2,.5},wide[2]={.28,.25},across=0;const double lo[2]={k?-.1:-.55,k?0.:-.1},hi[2]={k?1.5:1.1,k?.9:1.25};
 for(int round=0;round<5;round++){double mm[2]={m[0],m[1]};
  // Each way across by itself, then the best of them, the first one if two are alike.
  struct Found {double best,x=0,u=0,b[3]{};bool any=false;};std::vector<Found> found(list.size(),Found{best});run(int(list.size()),[&](int n){const double a=list[n];Found& o=found[n];double& best=o.best;const Stretch way=stretch(k,a,k?spread:0);for(int i=-3;i<=3;i++)for(int j=-3;j<=3;j++){const double x=std::clamp(m[0]+i*wide[0],lo[0],hi[0]),u=std::clamp(m[1]+j*wide[1],lo[1],hi[1]),b[3]={x,(k?1.6:.75)*u,(k?.75:.9)*u};
   V p[4],pad;bones(k,way,b,p,&pad);const V tip=p[2]+(p[3]-p[2])*.85;const double at=own(tip),plain=2*std::abs(at-r)+.25*norm(tip-middle),turned=.012*(1+(own(tip+pad*.004)-at)/.004)+.0012*(b[0]*b[0]+b[1]*b[1]+b[2]*b[2]);
   if(plain+turned>best+1e-9)continue;      // what a bone meets only makes it worse
   const double t=std::min(at,feel(tip,r))-r;double c=plain+(t<0?-10*t:0);
   for(int q=0;q<3;q++)for(double e:{.4,.8,1.}){const double d=feel(p[q]+(p[q+1]-p[q])*e,r)-r+.0008;if(d<0)c-=10*d;}
   c+=turned;if(c<best){best=c;for(int q=0;q<3;q++)o.b[q]=b[q];o.x=x;o.u=u;o.any=true;}}});
  for(std::size_t n=0;n<list.size();n++)if(const Found& o=found[n];o.any&&o.best<best){best=o.best;for(int q=0;q<3;q++)out[q]=o.b[q];mm[0]=o.x;mm[1]=o.u;across=list[n];}
  m[0]=mm[0];m[1]=mm[1];if(!k){list.clear();for(double s:{-1.,0.,1.})list.push_back(std::clamp(across+s*.12/(round+1),0.,1.));}for(double& w:wide)w*=.42;}
 return across;}
// The fist. The fingers close as before; then the pad of the thumb looks for a place on the first or second finger, or on the thing if that is in between.
// `flat`: a hand laid on a surface to turn, wipe or push it, the thumb beside the palm.
// The thumb looks long for its place. Where that is not worth it, it only closes this far across, or is left out.
constexpr double THUMB_SEARCHES=9,THUMB_NOT=8;
template<class F> Grip close_round(F gap,double most=1,bool flat=false,double side=THUMB_SEARCHES){
 static const double fist[3]={1.45,1.70,1.10},lay[3]={.60,.50,.35},thumb[3]={.95,.75,.90},none[3]={0,0,0};Grip g;std::vector<Lane> lanes;
 for(int k=1;k<5;k++){close_one(k,gap,flat?lay:fist,none,most,0,0,g.bend[k]);V p[4];bones(k,g.bend[k],0,0,p);for(int j=0;j<3;j++)lanes.push_back({p[j],p[j+1],fingers()[k].r});}
 if(side==THUMB_NOT)return g;
 auto near=[&](V q,double need=9){return std::min(gap(q,need),off_lanes(lanes,q));};
 if(side<THUMB_NOT){static const double open[3]={-.7,-.35,-.15};g.across=side;close_one(0,near,thumb,open,most,side,0,g.bend[0]);return g;}
 auto inside=[&](const double* b,double a){V p[4];bones(0,b,a,0,p);double v=0;for(int j=0;j<3;j++)for(double t:{.35,.7,1.})v+=std::max(0.,fingers()[0].r-.0015-near(p[j]+(p[j+1]-p[j])*t,fingers()[0].r));return v;};
 // The thumb beside the palm, or as far to one side and as far open as it must be to be free; then it closes.
 auto beside=[&]{static const double open[3]={-.7,-.35,-.15};double best=1e9;
  for(double a:{-1.15,-.75,-.35,.05,.45}){double from[3]{},b[3],least=1e9;for(double s:{0.,.3,.6,1.}){for(int q=0;q<3;q++)b[q]=open[q]*s;const double v=inside(b,a);if(v<least-1e-6){least=v;for(int q=0;q<3;q++)from[q]=b[q];}}
   close_one(0,near,thumb,from,most,a,0,b);V p[4];bones(0,b,a,0,p);const double c=20*inside(b,a)+std::max(0.,near(p[2]+(p[3]-p[2])*.85)-fingers()[0].r)+.004*(a+1.15);
   if(c<best){best=c;g.across=a;for(int q=0;q<3;q++)g.bend[0][q]=b[q];}}};
 if(flat){beside();return g;}
 double best=1e9;for(int k:{1,2})for(int j:{1,2}){V p[4];bones(k,g.bend[k],0,0,p);const V m=(p[j]+p[j+1])*.5;double b[3];const double a=look(0,near,near,m,{0,.2,.4,.6,.8,1},0,b);bones(0,b,a,0,p);const V tip=p[2]+(p[3]-p[2])*.85;
  const double c=std::abs(near(tip)-fingers()[0].r)+.15*norm(tip-m)+.004*(k-1)+.006*std::max(0.,-b[0]);if(c<best){best=c;g.across=a;for(int q=0;q<3;q++)g.bend[0][q]=b[q];}}
 if(inside(g.bend[0],g.across)>.004)beside();      // no way round it for the thumb
 return g;
}
// Fingers without work hang curled, the little one most; they open as far as something is in the way.
template<class F> void rest(int k,F gap,double spread,double* b){
 static const double idle[5][3]={{},{.34,.52,.28},{.48,.72,.38},{.64,.90,.46},{.80,1.00,.50}};
 double least=1e9;for(double c:{1.,.85,.7,.55,.4,.2,1.25,1.5}){double n[3],v=c>1?.004*(c-1):.012*(1-c);for(int j=0;j<3;j++)n[j]=idle[k][j]*c;V p[4];bones(k,n,0,spread,p);for(int j=0;j<3;j++)for(double t:{.35,.7,1.})v+=std::max(0.,fingers()[k].r-.0005-gap(p[j]+(p[j+1]-p[j])*t,fingers()[k].r));if(v<least){least=v;for(int j=0;j<3;j++)b[j]=n[j];}}
}
// Where the middle of a round thing of radius r sits between the pads of thumb and fingers; the axis of the thing is (0,.548,.837), pointing away from the hand.
inline V pinch_spot(double r=.0105){const double d=r-.0105;return {.022-.5*d,.050-.9*d,.082-1.9*d};}
// Pads of the thumb and of the fingers of `only` (bits 1, 2, 3, 4) on the thing, beside `middle`. Two fingers for a nut or a screw, three for the head of a ratchet.
template<class O,class F,class R=InOrder> Grip pinch(O own,F gap,V middle,int only=0b110,double spread=0,R run={}){
 Grip g;g.spread=spread;std::vector<Lane> lanes;
 run(4,[&](int n){const int k=n+1;if(only>>k&1){look(k,own,gap,middle,{0},spread,g.bend[k]);V q[4];bones(k,g.bend[k],0,spread,q);if(k>1&&own(q[2]+(q[3]-q[2])*.85)>fingers()[k].r+.005)rest(k,gap,spread,g.bend[k]);}else rest(k,gap,spread,g.bend[k]);});
 for(int k=1;k<5;k++){V p[4];bones(k,g.bend[k],0,spread,p);for(int j=0;j<3;j++)lanes.push_back({p[j],p[j+1],fingers()[k].r});}
 g.across=look(0,own,[&](V q,double need=9){return std::min(gap(q,need),off_lanes(lanes,q));},middle,{.2,.4,.6,.8,1},0,g.bend[0],run);return g;
}
inline V bar_spot(double r){return {0,.032,PALM+r};}

// ---------- muscles ----------
// Static pull of a strong man standing: one hand, both hands, and with the weight of the body on the lever, N; between thumb and fingers; weight that
// arms can hold up (DIN 33411, NASA-STD-3000).
constexpr double ONE_HAND=280,BOTH_HANDS=520,WITH_WEIGHT=760,PINCH=45,HEFT=330;
constexpr double ARM_UPPER=.300,ARM_FORE=.270,REACH=ARM_UPPER+ARM_FORE-.004;
// Hill's curve: the faster a muscle shortens, the less it pulls. Share of the free speed that is left under this share of its force.
inline double hill(double share){share=std::clamp(share,0.,1.);return (1-share)/(1+3*share);}
} // namespace grasp
