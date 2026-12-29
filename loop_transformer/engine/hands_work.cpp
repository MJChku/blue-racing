// A mechanic at work: a body that walks and bends, two hands with the reach and force of a person, tools, parts, screws and the room.
// The frames of body, hands, fingers, tools, parts and screws are written down in race/pose.js.
// Every part and screw is data (parts/, through mechanic.py). Nothing here knows a name. The laws are in physics/grasp.hpp; how it is used stands in DESIGN.md.
#include <array>
#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <cstring>
#include <deque>
#include <functional>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <tuple>
#include <queue>
#include <thread>
#include <unordered_map>
#include "../physics/grasp.hpp"
#include "shop.hpp"
#include "pair.hpp"
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wmisleading-indentation"
namespace work {
using namespace grasp;
// What hands and eyes notice; the same order as NOTES in mechanic.py.
enum Note {none,done,far,blocked,held,sits,heavy,full,empty,nothing,wrong,stalls,spins,clicks,out,broke,stretched,fell,shut,stays,loose,lost,under,home,seated,ends,off,beyond,slips,stiff,low,bears};
enum Kind {no,tool,part,screw,control};
struct Thing {int kind=no,i=-1;explicit operator bool()const{return kind!=no;}bool operator==(const Thing& o)const{return kind==o.kind&&i==o.i;}};
// Points on a skin, those together that lie together (12 cm): a group that passes beside something need not be looked at point by point.
struct Groups {
 struct Group {V mid;double far=0;int first=0,last=0;};std::vector<Group> l;std::vector<V> skin;
 void sort(const std::vector<V>& all){
  constexpr double G=.12;skin.clear();l.clear();if(all.empty())return;V from=all[0];for(V q:all)from={std::min(from.x,q.x),std::min(from.y,q.y),std::min(from.z,q.z)};
  std::vector<std::pair<int,int>> at;at.reserve(all.size());for(int i=0;i<int(all.size());i++){const V q=all[i]-from;at.push_back({(int(q.x/G)*256+int(q.y/G))*256+int(q.z/G),i});}std::sort(at.begin(),at.end());
  for(std::size_t i=0;i<at.size();i++){if(!i||at[i].first!=at[i-1].first)l.push_back({{},0,int(i),int(i)});skin.push_back(all[at[i].second]);l.back().last=int(i)+1;}
  for(auto& g:l){for(int i=g.first;i<g.last;i++)g.mid=g.mid+skin[i];g.mid=g.mid*(1./(g.last-g.first));for(int i=g.first;i<g.last;i++)g.far=std::max(g.far,norm(skin[i]-g.mid));g.far+=1e-6;}}
};
struct Shape {
 Groups groups;
 std::vector<Form> forms;std::vector<Cloud> cloud;std::vector<V> skin;V lo{},hi{},middle{};double far=0;
 bool known()const{return !forms.empty()||!cloud.empty();}
 // Distance to it. What is `within` or more may come out as anything that is no less.
 double gap(V p,double within=9)const{
  double d=9;const auto one=[&](int i){if(d<=-1)return;const double m=std::min(d,within),s=m+forms[i].far;const V e=p-mid[i];const double ee=dot(e,e);if(s>1e-9&&ee>s*s*(1+1e-9))return;if(std::sqrt(ee)-forms[i].far<m)d=std::min(d,forms[i].gap(p));};
  const int c=within<=CLOSE&&!first.empty()?cell(p):-1;if(c>=0)for(int k=first[c];k<first[c+1];k++)one(few[k]);else for(int i=0;i<int(forms.size());i++)one(i);
  for(const auto& c_:cloud)d=std::min(d,c_.gap(p,std::min(d,within)));return d;}
 // Of a part of many pieces (a frame of tubes) few are near a place: which, for cells of 5 cm round it.
 static constexpr double CLOSE=.10,CELL=.05;std::vector<V> mid;std::vector<int> first,few;V from{};int n[3]{};bool even=true;      // even: no piece of it is only a sector of a ring, for which the distance is no real distance
 int cell(V p)const{const int x=int((p.x-from.x)/CELL),y=int((p.y-from.y)/CELL),z=int((p.z-from.z)/CELL);return p.x<from.x||p.y<from.y||p.z<from.z||x>=n[0]||y>=n[1]||z>=n[2]?-1:(x*n[1]+y)*n[2]+z;}
 void sort_forms(){if(forms.size()<9)return;from=lo-V{CLOSE,CLOSE,CLOSE};const V s=hi-lo+V{2*CLOSE,2*CLOSE,2*CLOSE};n[0]=int(s.x/CELL)+1;n[1]=int(s.y/CELL)+1;n[2]=int(s.z/CELL)+1;const double r=CLOSE+.5*CELL*std::sqrt(3.)+1e-6;
  first={0};for(int x=0;x<n[0];x++)for(int y=0;y<n[1];y++)for(int z=0;z<n[2];z++){const V c=from+V{x+.5,y+.5,z+.5}*CELL;for(int i=0;i<int(forms.size());i++)if(norm(c-mid[i])-forms[i].far<r&&forms[i].low(c)<r)few.push_back(i);first.push_back(int(few.size()));}}
 bool far_from(V p,double r)const{if(!cloud.empty())return false;for(std::size_t i=0;i<forms.size();i++)if(norm(p-mid[i])-forms[i].far<r&&forms[i].low(p)<r)return false;return true;}      // all of it is farther than r for certain
 bool beside(V p,double r)const{return p.x<lo.x-r||p.x>hi.x+r||p.y<lo.y-r||p.y>hi.y+r||p.z<lo.z-r||p.z>hi.z+r;}      // farther than r for certain
 void ready(int most){
  for(auto& f:forms){f.ready();mid.push_back(f.middle());even=even&&(f.kind!=Form::round||f.sector>=3.14);}
  std::vector<V> all;for(auto& c:cloud){all.insert(all.end(),c.p.begin(),c.p.end());c.p={};}
  for(const auto& f:forms)f.skin(.014,[&](V p){all.push_back(p);});
  if(all.empty())return;
  // Points deep inside another piece of the same part touch nothing.
  if(forms.size()>1){std::vector<V> keep;for(V p:all)if(gap(p)>-.004)keep.push_back(p);if(keep.size()>20)all=keep;}
  lo=hi=all[0];for(V p:all){lo={std::min(lo.x,p.x),std::min(lo.y,p.y),std::min(lo.z,p.z)};hi={std::max(hi.x,p.x),std::max(hi.y,p.y),std::max(hi.z,p.z)};}
  middle=(lo+hi)*.5;for(V p:all)far=std::max(far,norm(p-middle));
  sort_forms();
  const std::size_t step=std::max<std::size_t>(1,(all.size()+most-1)/most);std::size_t j=0;
  // Every n-th of a shuffled row, so that no side is left out.
  for(std::size_t i=0;i<all.size();i++){j=(j+7919)%all.size();if(i%step==0)skin.push_back(all[j]);}
  groups.sort(skin);
 }
};
// What says where something is. Whoever changes it leaves a mark, so that what was worked out from it is worked out again, and only then.
inline std::atomic<std::uint64_t> moves{1};
template<class T> struct Kept {T v{};std::uint64_t mark=0;Kept()=default;Kept(const T& x):v(x){}Kept(const Kept&)=default;Kept& operator=(const Kept& o){return *this=o.v;}Kept& operator=(const T& x){v=x;mark=++moves;return *this;}Kept& operator+=(const T& x){return *this=v+x;}Kept& operator-=(const T& x){return *this=v-x;}operator const T&()const{return v;}T operator+()const{return v;}};
struct Stood:Pose {std::uint64_t mark=0;Stood()=default;Stood(const Pose& p):Pose(p){}Stood(const Stood&)=default;Stood& operator=(const Stood& o){return *this=static_cast<const Pose&>(o);}Stood& operator=(const Pose& p){static_cast<Pose&>(*this)=p;mark=++moves;return *this;}};      // change it as a whole
enum Where {fitted,lying,carried,away,riding};      // away: not in the room (in the store, or lost); riding: off the car, but still on `root`
struct Part {int face=0;      // which of its two broad sides was up when it was last laid down: 1, -1
 
 double mass=1;Pose seat;Stood at;Shape s;std::vector<int> needs,users,screws,into;int group=0,twin=-1;Kept<int> root=-1;Kept<Where> where=fitted;V explode{};
 V v{},w{};bool falls=false;double quiet=0;int version=1;};
enum Head {HEX,NUT,SOCKET,TORX,CROSS};
enum Place {IN,TRAY,HAND,BIT,DROPPED,POUCH};
struct Screw {int of=-1,onto=-1,head=HEX;V pos{},axis{};double size=10,length=20,pitch=1,diameter=6;const phys::Screw* t=nullptr;Place where=IN;Pose at;int version=1;double felt=0,phase=0,unsure=1;bool rests=true,anew=false;V v{};double shown[3]{-1,-1,-1};};      // t: its thread, which the engine of the car has, see shop.hpp; unsure: how little the hand knows of the way of its hole, from 1 down; anew: put in since it was last tight
struct Tool {
 int kind=0;double lever=.2,least=0,most=100,bar=.012,neck=.05;    // neck: from the head of the screw to the middle of the handle; lever: to where the hand pulls
 bool ratchet=false,reads=false,axial=false,impact=false,bits=false,gauge=false;     // axial: turned like a screwdriver
 int heads=0;double mass=.5;std::vector<double> longer;Shape s;Pose home,at;bool carried=false;double size=0,ext=0,set=0;int screw=-1,version=1;bool falls=false;};
using grasp::Grip;
struct Hand {Pose x,rel;Grip grip,goal;Thing holds;double speed=0;};
struct Body {double x=2.0,z=2.5,yaw=pi,high=1.42,lean=.05,step=0,lie=0;};      // lie: 0 upright, 1 on his back on the roller board, the feet to where he would look
// How somebody is built. The measures were taken from a man of 1.75 m and 75 kg: lengths go with the height, strength with the weight (an estimate, for people who do this work every day).
struct Build {double tall=1.75,kilos=75,k=tall/1.75,might=kilos/75,upper=ARM_UPPER*k,fore=ARM_FORE*k,reach=upper+fore-.004,half=.19*k,stands=1.42*k,crouch=.46*k,thigh=.44*k,heft=HEFT*might,wrists=45*might,one_hand=ONE_HAND*might,with_weight=WITH_WEIGHT*might;};      // half: from the middle to a shoulder; stands, crouch: height of the shoulders; wrists: N m, both hands on an edge with the thumbs over it
struct Box {V lo,hi;bool stands=true;V c=(lo+hi)*.5,h=(hi-lo)*.5;};
struct Work;using Task=std::function<int(double)>;

struct Work {
 Build is;
 std::vector<Part> parts;std::vector<Screw> screws;std::vector<Tool> tools;std::vector<Box> room;
 Kept<double> lift=0.,spin[4]{};double most_lift=1.75,time=0;V wheel[4]{},panel{1.86,1.25,.06};Hand hands[2];Body body;
 std::deque<Task> todo;std::vector<Task> soon;int note=none;Thing who;double value=0;int count=1;
 // What the hand is turning now.
 struct {bool on=false;int tool=-1,screw=-1,hand=0;double angle=0,lo=0,hi=0,lifted=0,torque=0,first=-1,drag=0;bool both=false;} job;      // first: N m when it broke loose; drag: the most that it took while its faces were apart
 struct {bool on=false;V move{};double twist=0;} lead;      // of a person at the page
 V tray_at{3.35,.92,-2.55};
 double pull_way[4]{};                                   // the last way out that was found
 int touch(){return ++count;}

 // ---------- where things are ----------
 Pose car()const{return {{0,lift,0},{}};}
 Pose group(int g)const{if(g<1)return car();const Q q=rotation({1,0,0},spin[g-1]);const V c=wheel[g-1];return {c+V{0,lift,0}-basis(q)*c,q};}
 // What a part is on: -1 the car, else the part off the car that carries it, or itself.
 int base(int i)const{const Part& p=parts[i];return p.where==fitted?-1:p.where==riding?+p.root:p.where==away?-2:i;}
 // The frame of the car as this part has it, also when it lies on the bench with other parts on it.
 Pose frame_of(int i)const{const Part& p=parts[i];if(p.where==fitted)return group(p.group);const Part& r=p.where==riding?parts[p.root]:p;return r.at*inverse(r.seat);}
 Pose pose_of(int i)const{const Part& p=parts[i];return p.where==fitted||p.where==riding?frame_of(i)*p.seat:Pose(p.at);}
 Pose pose(const Part& p)const{return pose_of(int(&p-parts.data()));}
 V outward(const Screw& s)const{return frame_of(s.of).turn(s.axis);}
 double depth(const Screw& s)const{return s.t->turns*s.pitch*1e-3;}
 double seat_out(const Screw& s)const{return std::max(0.,s.t->seat-s.t->turns)*s.pitch*1e-3;}
 V head(const Screw& s)const{return frame_of(s.of).at(s.pos)+outward(s)*seat_out(s);}
 double head_high(const Screw& s)const{return s.head==NUT?.9e-3*s.diameter:s.head==SOCKET?1e-3*s.diameter:.65e-3*s.diameter;}
 double head_wide(const Screw& s)const{return s.head==HEX||s.head==NUT?.55e-3*s.size:.8e-3*s.diameter;}
 V top(const Screw& s)const{return head(s)+outward(s)*(s.head==HEX||s.head==NUT?.5*head_high(s):head_high(s));}
 Pose screw_pose(const Screw& s)const{
  if(s.where!=IN)return s.at;
  return {head(s),rotation(outward(s),s.phase)*frame_yz(outward(s),across(outward(s)))};}
 Pose pose(Thing t)const{return t.kind==tool?tools[t.i].at:t.kind==part?pose(parts[t.i]):t.kind==screw?screw_pose(screws[t.i]):Pose{panel,{}};}
 double mass(Thing t)const{return t.kind==part?parts[t.i].mass:t.kind==tool?tools[t.i].mass:t.kind==screw?.03:0;}
 void put_at(Thing t,Pose p){
  if(t.kind==tool){auto& k=tools[t.i];k.at=p;k.version=touch();if(k.screw>=0){auto& s=screws[k.screw];s.at={p.at({0,-.5*head_high(s),0}),p.q};s.version=touch();}}
  if(t.kind==part){parts[t.i].at=p;parts[t.i].version=touch();for(auto& q:parts)if(q.where==riding&&q.root==t.i)q.version=count;}if(t.kind==screw){screws[t.i].at=p;screws[t.i].version=touch();}}

 // A part with everything that sits on nothing else: it comes off, lies and is carried as one thing. In the frame of the part.
 struct Whole {bool beside(V p,double r)const{return p.x<lo.x-r||p.x>hi.x+r||p.y<lo.y-r||p.y>hi.y+r||p.z<lo.z-r||p.z>hi.z+r;}int of=-1,made=-1;std::vector<int> m;std::vector<Pose> rel;std::vector<M> back;std::vector<V> skin;V lo{},hi{},middle{};double far=0,mass=0;
  std::vector<char> in;bool has(int i)const{return in[i];}void add(int i){m.push_back(i);in[i]=1;}};
 // Where the metal of such a thing may be, in cells of 4 cm in its own frame: in a cell without a mark no point is nearer to it than 5 mm. Most of the way of a big panel leads through such cells.
 struct Cells {static constexpr double CELL=.04;int made=-1;V from{};int n[3]{};std::vector<unsigned char> near_;std::vector<int> sum;      // sum: how many marks lie before each corner of the grid
  Groups points;      // on its skin
  // Whether a box holds a marked cell.
  bool any(V lo,V hi)const{const double A[3]={lo.x-from.x,lo.y-from.y,lo.z-from.z},B[3]={hi.x-from.x,hi.y-from.y,hi.z-from.z};int a[3],b[3];for(int k=0;k<3;k++){a[k]=std::clamp(int(std::floor((A[k]-1e-6)/CELL)),0,n[k]);b[k]=std::clamp(int(std::floor((B[k]+1e-6)/CELL))+1,0,n[k]);if(a[k]>=b[k])return false;}
   const auto S=[&](int x,int y,int z){return sum[(std::size_t(x)*(n[1]+1)+y)*(n[2]+1)+z];};
   return S(b[0],b[1],b[2])-S(a[0],b[1],b[2])-S(b[0],a[1],b[2])-S(b[0],b[1],a[2])+S(a[0],a[1],b[2])+S(a[0],b[1],a[2])+S(b[0],a[1],a[2])-S(a[0],a[1],a[2])>0;}
  void sort(const std::vector<V>& l){
   sum.assign(std::size_t(n[0]+1)*(n[1]+1)*(n[2]+1),0);const auto S=[&](int x,int y,int z)->int&{return sum[(std::size_t(x)*(n[1]+1)+y)*(n[2]+1)+z];};
   for(int x=0;x<n[0];x++)for(int y=0;y<n[1];y++){int row=0;for(int z=0;z<n[2];z++){row+=near_[std::size_t(x*n[1]+y)*n[2]+z];S(x+1,y+1,z+1)=row+S(x,y+1,z+1)+S(x+1,y,z+1)-S(x,y,z+1);}}
   points.sort(l);}
  // The part of the way x+go*s (s from 0 to `most`) that has marked cells on it; from>to: none.
  void narrow(V x,const double G[3],const double I[3],double& from_,double& to)const{const double X[3]={x.x-from.x,x.y-from.y,x.z-from.z};double a=from_,b=to;      // G: the way, I: one over it
   for(int k=0;k<3;k++){const double top=n[k]*CELL;if(std::abs(G[k])<1e-9){if(X[k]<=0||X[k]>=top){to=-1;return;}continue;}const double u=-X[k]*I[k],v=(top-X[k])*I[k];a=std::max(a,std::min(u,v));b=std::min(b,std::max(u,v));}
   if(a>b){to=-1;return;}
   int c[3];double next[3],each[3];for(int k=0;k<3;k++){c[k]=std::clamp(int(std::floor((X[k]+G[k]*a)/CELL)),0,n[k]-1);const bool still=std::abs(G[k])<1e-9;each[k]=still?1e9:CELL*std::abs(I[k]);next[k]=still?1e9:((c[k]+(G[k]>0))*CELL-X[k])*I[k];}
   double at=a,first=1e9,last=-1;for(;;){const int k=next[0]<next[1]?next[0]<next[2]?0:2:next[1]<next[2]?1:2;const double end=std::min(next[k],b);if(near_[std::size_t(c[0]*n[1]+c[1])*n[2]+c[2]]){first=std::min(first,at);last=end;}
    if(next[k]>=b)break;at=next[k];next[k]+=each[k];c[k]+=G[k]>0?1:-1;if(c[k]<0||c[k]>=n[k])break;}
   if(last<0){to=-1;return;}from_=std::max(from_,first-1e-6);to=std::min(to,last+1e-6);}};
 mutable std::vector<std::unique_ptr<Cells>> cells;
 const Cells& cells_of(int i)const{
  const Whole& w=whole(i);if(cells.size()<parts.size())cells.resize(parts.size());if(!cells[i])cells[i]=std::make_unique<Cells>();Cells& c=*cells[i];if(c.made==joints)return c;
  c.made=joints;constexpr double S=Cells::CELL,room=.0105;const double r=.0055+.5*S*std::sqrt(3.);c.from=w.lo-V{room,room,room};const V s=w.hi-w.lo+V{2*room,2*room,2*room};c.n[0]=int(s.x/S)+1;c.n[1]=int(s.y/S)+1;c.n[2]=int(s.z/S)+1;c.near_.assign(std::size_t(c.n[0])*c.n[1]*c.n[2],0);
  const auto in=[&](double x,double f,int n_){return std::clamp(int(std::floor((x-f)/S)),0,n_-1);};
  const auto round=[&](V lo,V hi,double r_,const auto& look){for(int x=in(lo.x-r_,c.from.x,c.n[0]);x<=in(hi.x+r_,c.from.x,c.n[0]);x++)for(int y=in(lo.y-r_,c.from.y,c.n[1]);y<=in(hi.y+r_,c.from.y,c.n[1]);y++)for(int z=in(lo.z-r_,c.from.z,c.n[2]);z<=in(hi.z+r_,c.from.z,c.n[2]);z++){
   unsigned char& near=c.near_[std::size_t(x*c.n[1]+y)*c.n[2]+z];if(!near&&look(c.from+V{x+.5,y+.5,z+.5}*S))near=1;}};
  for(std::size_t k=0;k<w.m.size();k++){const Shape& q=parts[w.m[k]].s;
   for(std::size_t f=0;f<q.forms.size();f++){const V m=w.rel[k].at(q.mid[f]);round(m,m,q.forms[f].far+r,[&](V x){return q.forms[f].low(w.back[k]*(x-w.rel[k].x))<r;});}
   for(const auto& l:q.cloud)for(std::size_t e=0;e<l.x.size();e++){const V m=w.rel[k].at({l.x[e],l.y[e],l.z[e]});round(m,m,l.thick+.0055,[](V){return true;});}}
  c.sort(w.skin);return c;}
 int joints=0;mutable std::vector<std::unique_ptr<Whole>> wholes;          // joints: counts what came off and went on
 bool attached(int i)const{return parts[i].where==fitted||parts[i].where==riding;}
 const Whole& whole(int i)const{
  if(wholes.size()<parts.size())wholes.resize(parts.size());if(!wholes[i])wholes[i]=std::make_unique<Whole>();
  Whole& w=*wholes[i];if(w.of==i&&w.made==joints)return w;w=Whole{};w.of=i;w.made=joints;w.in.assign(parts.size(),0);w.add(i);
  if(attached(i)){const int b=base(i);
   for(std::size_t k=0;k<w.m.size();k++)for(int u:parts[w.m[k]].users){if(!attached(u)||base(u)!=b||w.has(u))continue;bool only=true;
    for(int n:parts[u].needs)if(!w.has(n))only=false;for(int j:parts[u].screws)if(screws[j].onto!=u)only=true;      // what is screwed on sits on what its screws hold it to; with those out it comes along
    for(int j:parts[u].screws)if(tight(screws[j])&&screws[j].onto!=u&&!w.has(screws[j].onto))only=false;if(only)w.add(u);}}
  else for(int k=0;k<int(parts.size());k++)if(parts[k].where==riding&&parts[k].root==i)w.add(k);
  bool first=true;
  for(int k:w.m){const Part& q=parts[k];w.mass+=q.mass;w.rel.push_back(k==i?Pose{}:inverse(parts[i].seat)*q.seat);w.back.push_back(transpose(basis(w.rel.back().q)));if(!q.s.known())continue;
   for(int c=0;c<8;c++){const V x=w.rel.back().at({c&1?q.s.lo.x:q.s.hi.x,c&2?q.s.lo.y:q.s.hi.y,c&4?q.s.lo.z:q.s.hi.z});if(first)w.lo=w.hi=x;first=false;w.lo={std::min(w.lo.x,x.x),std::min(w.lo.y,x.y),std::min(w.lo.z,x.z)};w.hi={std::max(w.hi.x,x.x),std::max(w.hi.y,x.y),std::max(w.hi.z,x.z)};}
   const std::size_t n=std::max<std::size_t>(1,w.m.size()>6?w.m.size()/4:1);for(std::size_t c=0;c<q.s.skin.size();c+=n)w.skin.push_back(w.rel.back().at(q.s.skin[c]));}
  w.middle=(w.lo+w.hi)*.5;for(V x:w.skin)w.far=std::max(w.far,norm(x-w.middle));return w;}
 double gap_whole(const Whole& w,V p,double within=9)const{double d=within;for(std::size_t k=0;k<w.m.size();k++){const Shape& s=parts[w.m[k]].s;if(!s.known())continue;const V q=k?w.back[k]*(p-w.rel[k].x):p;if(d<1&&s.beside(q,d))continue;d=std::min(d,s.gap(q,d));}return d;}
 bool tight(const Screw& s)const{return s.where==IN&&s.t->holds();}
 // The threads are those of the car in the engine: nothing here keeps a second one.
 World* world=nullptr;int bench_=0;
 void watch(){for(auto& s:screws){const double now[3]={s.t->turns,s.t->clamp,s.t->good};if(!std::equal(now,now+3,s.shown)){std::copy(now,now+3,s.shown);s.version=touch();}}}
 Kept<int> focus=-1;                                            // the thing off the car that is worked on: its parts count as metal, too

 // ---------- the metal around ----------
 // Distance to the fitted parts (and the benches, posts and floor), at most `within`. skip: parts that do not count.
 // Where every part is, kept until something moves (see Kept). Of those that sit in the car itself a grid tells which can be near a place: it is made cell by cell when somebody asks there,
 // holds all parts, on the car or not, and is good for ever, for the car as drawn does not change.
 struct Seen {V x;M T;V m,mid;bool here=false,held=false;std::uint64_t mark=0;};     // m, mid: the middle of the part, rounded as the two ways of asking always did
 mutable std::vector<Seen> seen;mutable std::vector<int> movable;mutable std::uint64_t seen_at=0,turned=0,ground_=0;mutable int seen_focus=-1;struct Drawn {V m;double far;int i;};mutable std::vector<Drawn> built;
 struct Grid {double cell,reach;std::unordered_map<std::int64_t,std::pair<int,int>> at;std::vector<int> l;};static inline const std::array<Grid,2> TWO{{{.08,.05,{},{}},{.16,.20,{},{}}}};static inline thread_local int hand_=0;
mutable std::array<Grid,2> grids[4]{TWO,TWO,TWO,TWO};      // one for each thread of a crew
 bool seated_(int i)const{return parts[i].group<1;}
 mutable bool calm=false;                              // several threads read: nothing here moves meanwhile, whatever moves in another garage
 struct Calm {bool& b;explicit Calm(const Work& w):b(w.calm){w.refresh();b=true;}~Calm(){b=false;}};
 // Three threads that wait for work and are never sent home: a new thread costs more than most of these jobs. They help one garage at a time; whoever finds them busy works alone.
 // Nobody waits for a helper that has not begun: on a full machine the work is then simply done without it.
 struct Helpers {std::mutex door,m;std::condition_variable wake,done;const std::function<void()>* f=nullptr;int places=0,busy=0;
  Helpers(){for(int k=1;k<4;k++)std::thread([this,k]{hand_=k;std::unique_lock<std::mutex> l(m);for(;;){wake.wait(l,[&]{return places>0;});places--;busy++;const auto* g=f;l.unlock();(*g)();l.lock();if(--busy==0)done.notify_all();}}).detach();}
  static Helpers& all(){static Helpers* h=new Helpers;return *h;}
  void help(int n,const std::function<void()>& g){
   const std::unique_lock<std::mutex> turn(door,std::try_to_lock);if(!turn){g();return;}
   {const std::lock_guard<std::mutex> l(m);f=&g;places=n;}wake.notify_all();g();
   std::unique_lock<std::mutex> l(m);places=0;done.wait(l,[&]{return busy==0;});}};
 // Does f() on this thread and up to three others; f takes the next piece of the work until none is left. Everything here is only read meanwhile. At once when the work is small.
 template<class F> void crew(std::size_t work_,F&& f)const{
  const int n=std::min({4,int(std::thread::hardware_concurrency()),int(work_)});if(n<2||hand_||calm){f();return;}
  const Calm calm_(*this);Helpers::all().help(n-1,std::function<void()>(std::ref(f)));}
 // The same for a number of single pieces.
 struct Together {const Work* w;template<class G> void operator()(int n,G f)const{std::atomic<int> next{0};const auto some=[&]{for(int i;(i=next++)<n;)f(i);};w->crew(n,some);}};
 void refresh()const{
  if(calm||(seen_at==moves&&seen.size()==parts.size()))return;
  const std::uint64_t now=moves;const bool fresh=seen.size()!=parts.size();if(fresh){seen.assign(parts.size(),{});for(auto& two:grids)for(auto& g:two){g.at.clear();g.l.clear();}built.clear();for(int i=0;i<int(parts.size());i++)if(const Part& q=parts[i];seated_(i)&&q.s.known())built.push_back({q.seat.at(q.s.middle),q.s.far,i});}
  const std::uint64_t t=std::max({lift.mark,spin[0].mark,spin[1].mark,spin[2].mark,spin[3].mark});const bool all=fresh||t>turned;bool other=all||seen_focus!=focus;turned=t;seen_focus=focus;if(all)ground_=now;
  for(int i=0;i<int(parts.size());i++){const Part& q=parts[i];std::uint64_t n=std::max({q.where.mark,q.root.mark,q.at.mark});if(q.where==riding)n=std::max({n,parts[q.root].where.mark,parts[q.root].at.mark});Seen& o=seen[i];if(!all&&n<=o.mark)continue;
   const bool held=(q.where==riding?parts[q.root].where:q.where)==carried;if(!held||!o.held)ground_=now;o.held=held;
   o.mark=n;other=true;if(q.where==away||!q.s.known()){o.here=false;continue;}const Pose at=pose(q);o.x=at.x;o.T=transpose(basis(at.q));o.mid=at.at(q.s.middle);const V c=q.seat.at(q.s.middle);o.m=q.where!=fitted?o.mid:q.group<1?V{c.x,c.y+lift,c.z}:group(q.group).at(c);}
  if(other){movable.clear();for(int i=0;i<int(parts.size());i++){const Part& q=parts[i];Seen& o=seen[i];o.here=q.s.known()&&(q.where==fitted||(focus>=0&&base(i)==focus));if(o.here&&(q.where!=fitted||!seated_(i)))movable.push_back(i);}}
  seen_at=now;}
 // The parts of the car itself that can be within the reach of this grid from p.
 std::pair<int,int> close_by(Grid& g,V p)const{
  p.y-=lift;const int x=int(std::floor(p.x/g.cell)),y=int(std::floor(p.y/g.cell)),z=int(std::floor(p.z/g.cell));auto [it,made]=g.at.try_emplace((std::int64_t(x)*2097152+y)*2097152+z);if(!made)return it->second;
  const V c=V{x+.5,y+.5,z+.5}*g.cell;const double r=g.reach+.5*g.cell*std::sqrt(3.)+1e-6;const int first=int(g.l.size());
  for(const auto& [m,far,i]:built){if(norm(c-m)>far+r)continue;const Part& q=parts[i];const V b=q.seat.back(c);if(!q.s.beside(b,r)&&!q.s.far_from(b,r))g.l.push_back(i);}
  return it->second={first,int(g.l.size())};}
 struct Around {V c;double r;};
 std::optional<Around> around;
 void look_round(V c,double r){around=Around{c,r};}
 double metal(V p,double within,int skip=-1,int skip2=-1,int* who_=nullptr)const{
  double d=within;refresh();
  const Whole* w=skip>=0?&whole(skip):nullptr;const bool in=around&&norm(p-around->c)+within<around->r;
  const auto one=[&](int i){const Seen& o=seen[i];if(!o.here||i==skip2)return;const V e=p-(in?o.mid:o.m);const Shape& s=parts[i].s;const double reach=s.far+d;if(dot(e,e)>reach*reach||(w&&w->has(i)))return;
   const V z=o.T*(p-o.x);if(s.beside(z,d))return;const double g=s.gap(z,d);if(g<d){d=g;if(who_)*who_=i;}};
  if(within>TWO[1].reach){for(int i=0;i<int(parts.size());i++)one(i);return d;}
  // One after the other as they are numbered: a panel says of what is not near only about how far it is, so the order counts.
  Grid& g=grids[hand_][within>TWO[0].reach];const auto [a,b]=close_by(g,p);auto k=movable.begin();
  for(int j=a;j<b;j++){const int i=g.l[j];for(;k!=movable.end()&&*k<i;++k)one(*k);if(parts[i].where==fitted)one(i);}for(;k!=movable.end();++k)one(*k);
  return d;}
 double walls(V p,double within)const{double d=std::min(within,p.y);for(const auto& b:room){const double x=std::abs(p.x-b.c.x)-b.h.x,y=std::abs(p.y-b.c.y)-b.h.y,z=std::abs(p.z-b.c.z)-b.h.z;if(x<d&&y<d&&z<d)d=std::min(d,joined(x,y,z));}return d;}

 // ---------- the way out ----------
 // How far part i can go along `dir` before its metal meets other metal deeper than it already lay in it as drawn. `clear`: the distance after which it touches nothing.
 struct Way {V dir{};double free=0,clear=0;int stop=-1;V bend{};double after=0;                       // bend, after: a second leg, first `free` along dir, then this
  V end()const{return dir*(after>0?free:std::min(free,clear+.05))+bend*after;}};
 // only_out: somebody only wants to know whether it comes out. Then the first metal that it meets is an answer (free 0), and `hint` is where it is looked for first.
 Way way(int i,V dir,double most,V from={},double deep=1,bool only_out=false,const std::vector<int>* hint=nullptr)const{
  const Cells& mark=cells_of(i);Way w;w.dir=dir;const Whole& p=whole(i);const Pose home=frame_of(i)*parts[i].seat,at{home.x+from,home.q};const V m=at.at(p.middle);w.clear=0;w.free=most;const int on=attached(i)?base(i):-1;
  constexpr double step=.006;const int n=int(most/step);
  const bool all_even=std::all_of(p.m.begin(),p.m.end(),[&](int u){return parts[u].s.even;});
  // One part of the car: how far it lets this one go. False: only_out, and that is settled.
  const auto against=[&](int k)->bool{const Part& q=parts[k];if(!attached(k)&&k!=on)return true;if((k==on?on:base(k))!=on||!q.s.known()||p.has(k))return true;
   const double most=w.free;      // no farther than the others let it
   const Pose o=pose(q);const V c=o.at(q.s.middle)-m;const double t=std::clamp(dot(c,dir),0.,most),r=p.far+q.s.far;const V e=c-dir*t;if(dot(e,e)>r*r)return true;
   // Points of each on the other, in the frame of the other; only those that come near it on the way.
   const auto coming=[&](const std::vector<V>& skin,const auto& on,const Pose& from,const Pose& to,V go){std::vector<V> l;const M a=basis(from.q),b=transpose(basis(to.q));go=b*go*most;
    for(V x:skin){const V y=b*(from.x+a*x-to.x),z=y+go;if(std::max(y.x,z.x)<on.lo.x-.02||std::min(y.x,z.x)>on.hi.x+.02||std::max(y.y,z.y)<on.lo.y-.02||std::min(y.y,z.y)>on.hi.y+.02||std::max(y.z,z.z)<on.lo.z-.02||std::min(y.z,z.z)>on.hi.z+.02)continue;l.push_back(y);}return l;};
   const M a=basis(at.q),b=transpose(basis(o.q)),c_=basis(o.q),d_=transpose(basis(at.q));const V there=b*dir,back=d_*dir*-1.;
   std::vector<V> mine;{const V go=there*most;const V far_lo=q.s.lo-V{.02+std::max(0.,go.x),.02+std::max(0.,go.y),.02+std::max(0.,go.z)},far_hi=q.s.hi+V{.02-std::min(0.,go.x),.02-std::min(0.,go.y),.02-std::min(0.,go.z)};
    static thread_local std::vector<V> near_;near_.clear();for(const auto& g:mark.points.l){const V y=b*(at.x+a*g.mid-o.x);const double f=g.far+1e-6;if(y.x+f<far_lo.x||y.x-f>far_hi.x||y.y+f<far_lo.y||y.y-f>far_hi.y||y.z+f<far_lo.z||y.z-f>far_hi.z)continue;near_.insert(near_.end(),mark.points.skin.begin()+g.first,mark.points.skin.begin()+g.last);}
    if(!near_.empty())mine=coming(near_,q.s,at,o,dir);}
   // Of its points those groups that come near metal of this one; the others only tell whether something of it is still within the box (see in_), and that is asked when the point asked last is out.
   std::vector<V> its,all_its;{const V go=back*most;for(const auto& g:q.s.groups.l){const V y=d_*(o.x+c_*g.mid-at.x);const V f{g.far,g.far,g.far};if(mark.any(y-f+V{std::min(0.,go.x),std::min(0.,go.y),std::min(0.,go.z)},y+f+V{std::max(0.,go.x),std::max(0.,go.y),std::max(0.,go.z)}))for(int i=g.first;i<g.last;i++)its.push_back(d_*(o.x+c_*q.s.groups.skin[i]-at.x));}}
   // Each point asks for its distance only while it is in the box round the other metal, and after that not before it can have come near: on a way of 1 cm no distance changes by more than 1 cm.
   // (3 mm are kept in hand, since the boxes go through points on the metal and round metal bulges out between them.)
   const int M=int(mine.size()),N=M+int(its.size());const bool even[2]={q.s.even,all_even};
   struct Point {V x;double from,to,deep=0,near_=0;};thread_local std::vector<Point> row;thread_local std::vector<std::array<double,2>> within_;thread_local std::vector<int> some;row.clear();within_.clear();some.clear();      // some: those that come near metal at all
   const auto span=[&](V x,V go,V lo,V hi,double r,double& from,double& to){from=0;to=most+1;const double X[3]={x.x,x.y,x.z},G[3]={go.x,go.y,go.z},L[3]={lo.x-r,lo.y-r,lo.z-r},H[3]={hi.x+r,hi.y+r,hi.z+r};
    for(int c=0;c<3;c++){if(std::abs(G[c])<1e-9){if(X[c]<L[c]-1e-6||X[c]>H[c]+1e-6)to=-1;continue;}const double u=(L[c]-X[c])/G[c],v=(H[c]-X[c])/G[c];from=std::max(from,std::min(u,v)-1e-6);to=std::min(to,std::max(u,v)+1e-6);}return from<=to;};
   for(int e=0;e<M;e++){Point o_{mine[e],0,0};if(!span(o_.x,there,q.s.lo,q.s.hi,.010,o_.from,o_.to))o_.to=-1;if(o_.to>=o_.from)some.push_back(e);row.push_back(o_);}
   const double way_[3]={back.x,back.y,back.z},over_[3]={1/back.x,1/back.y,1/back.z};
   for(int e=M;e<N;e++){Point o_{its[e-M],0,most+1};mark.narrow(o_.x,way_,over_,o_.from,o_.to);if(o_.to>=o_.from)some.push_back(e);row.push_back(o_);}
   V one=q.s.skin.empty()?V{1e9,0,0}:d_*(o.x+c_*q.s.skin[0]-at.x);bool looked=false;const auto when=[&]{looked=true;all_its=coming(q.s.skin,p,o,at,-dir);for(V x:all_its){double u,v;if(!span(x,back,p.lo,p.hi,.001,u,v))v=-1;within_.push_back({u,v});}};
   const auto gap_=[&](int e,double s){const V z=row[e].x+(e<M?there:back)*s;return e<M?q.s.beside(z,.02)?.02:std::min(.02,q.s.gap(z,.02)):gap_whole(p,z,.02);};
   double base=0;for(int e:some){Point& o_=row[e];if(o_.from>0)continue;const double g=gap_(e,0);base=std::min(base,g);if(even[e>=M]){o_.deep=g-.003;o_.near_=g-.007;}}
   base*=deep;const double most_=base-.0035;for(int e:some)row[e].deep-=most_;int last=some.empty()?-1:some[0];
   for(int j=1;j<=n&&j*step<w.free;j++){const double at_=j*step;bool hit=false,inside=false;const auto in_=[&](V x){return !p.beside(x+back*at_,0);};      // a wheel is off when nothing of the brake is within it any more
    inside=in_(one);if(!inside&&!looked)when();for(std::size_t e=0;e<all_its.size()&&!inside;e++)if(at_>=within_[e][0]&&at_<=within_[e][1]&&in_(all_its[e])){inside=true;one=all_its[e];}
    const auto ask=[&](int e){Point& o_=row[e];if(at_<o_.from||at_>o_.to||(at_<o_.deep&&(inside||at_<o_.near_)))return;const double g=gap_(e,at_);hit=g<most_;inside=inside||g<.004;if(even[e>=M]){o_.deep=at_+g-.003-most_;o_.near_=at_+g-.007;}};
    if(last>=0)ask(last);for(std::size_t e=0;e<some.size()&&!hit;e++){ask(some[e]);if(hit)last=some[e];}
    if(hit){w.free=(j-1)*step;w.stop=k;return false;}
    if(inside)w.clear=std::max(w.clear,j*step);
    else if(dot(c-dir*(j*step),dir)<0&&norm(c-dir*(j*step))>r)break;}
   return true;};
  if(only_out){      // Metal with a real distance (even) is within 4 mm just before it touches, so what meets such a part first is not out (see is_out). One such part is looked for, then whether another kind comes before it.
   const auto fair=[&](int k){return all_even&&parts[k].s.even;};bool met=false;
   if(hint)for(int k:*hint)if(!met&&fair(k))met=!against(k);
   for(int k=0;k<int(parts.size())&&!met;k++)if(fair(k))met=!against(k);
   if(met){for(int k=0;k<int(parts.size());k++)if(!fair(k))against(k);
    if(!fair(w.stop))for(int k=0;k<int(parts.size());k++)if(fair(k))against(k);
    if(fair(w.stop)){const int k=w.stop;w={};w.dir=dir;w.stop=k;return w;}}
   w={};w.dir=dir;w.free=most;}
  for(int k=0;k<int(parts.size());k++)against(k);
  return w;}
 // Whether part i stays in its place without a screw and without a hand.
 bool rests(int i)const{if(!attached(i))return true;if(const int b=base(i);b>=0&&parts[b].where==lying)return true;
  for(const V lean:{V{0,0,0},V{.5,0,0},V{-.5,0,0},V{0,0,.5},V{0,0,-.5}}){      // neither straight down nor off to a side: an edge that it only touches does not carry it
   const auto d=once(12,10,[&]{return way(i,unit(V{lean.x,-1,lean.z}),.05);});if(d.free>=.045)return false;
   for(const auto& t:screws)if(d.stop>=0&&t.of==d.stop&&t.onto==i)return false;}      // what only hangs on the part itself, or links it to the car, carries nothing
  return true;}
 // Whether one body is not enough: too heavy for both arms, or it has to be held with one hand while the other works, and is too heavy for that.
 // One person cannot turn it over in the air: it is longer than the arms are apart.
 bool too_long(int i)const{const V e=whole(i).hi-whole(i).lo;return std::max({e.x,e.y,e.z})>1.5*is.reach;}
 // One person cannot lay it down: hands at both edges of the broad side, he crouches, and the arms still end before the floor.
 bool too_broad(int i)const{const V e=whole(i).hi-whole(i).lo;const double across=e.x+e.y+e.z-std::max({e.x,e.y,e.z})-std::min({e.x,e.y,e.z});return std::hypot(std::max(0.,.5*across+.04-is.half),is.crouch-.05)>is.reach-.03;}
 bool too_much(int i)const{const double m=whole(i).mass*9.81;return m>is.heft||(mate&&attached(i)&&m>is.heft*.55&&!rests(i));}
 // The way in which a part comes off, from the metal round it; `on`: as if it were already on this base (-1 the car).
 double going(int i)const{return std::clamp(2*whole(i).far+.05,.08,.5);}
 struct Try {V dir,from{};Way w{};};
 // Many ways at once. Each is worked out by itself and only reads what is here, so the number of threads changes nothing in it.
 void try_all(int i,std::vector<Try>& l,double most,std::size_t first,std::size_t last)const{
  cells_of(i);std::atomic<std::size_t> next{first};const auto some=[&]{for(std::size_t k;(k=next++)<last;)l[k].w=way(i,l[k].dir,most,l[k].from);};
  crew(last-first,some);}
 Way way_out(int i)const{
  const Part& p=parts[i];std::vector<V> dirs;const Pose g=frame_of(i);auto add=[&](V d){if(norm(d)<1e-6)return;d=unit(d);for(V e:dirs)if(dot(e,d)>.995)return;dirs.push_back(d);};
  for(int j:p.screws)if(screws[j].onto!=i)add(outward(screws[j]));
  add(g.turn(p.explode));const std::size_t first=dirs.size();
  for(V a:{V{1,0,0},V{0,1,0},V{0,0,1}})for(double s:{1.,-1.}){add(g.turn(p.seat.turn(a))*s);add(g.turn(a)*s);}
  Way best;double score=-1;const double need=going(i);
  std::vector<Try> all;for(V d:dirs)all.push_back({d});std::size_t done=0;      // most often the first way is free, or one of the next few
  for(std::size_t k=0;k<dirs.size();k++){const V d=dirs[k];if(k==done){done=k?k<first?std::min(first,k+4):thinks?std::min(dirs.size(),k+5):dirs.size():1;all=once(6,int(3+3*(done-k)),[&]{auto l=all;try_all(i,l,need,k,done);return l;});}const Way& w=all[k].w;const bool out=is_out(w,i);
   const double v=(out?10-w.clear*4:w.free*4)+.4*dot(d,unit(g.turn(p.explode)));if(v>score){score=v;best=w;}if(out&&k<first&&w.clear<.12)break;}
  // No straight way: along the best three first, then round the corner.
  if(!is_out(best,i)){std::vector<Way> part_;for(const auto& [d,o,w]:all)if(w.free>.03)part_.push_back(w);std::sort(part_.begin(),part_.end(),[](const Way& a,const Way& b){return a.free>b.free;});if(part_.size()>3)part_.resize(3);
   double least=1e9;std::vector<Try> legs;for(const Way& w:part_)for(double t:{1.,.8,.6,.4})for(V d:dirs)if(std::abs(dot(d,w.dir))<=.9)legs.push_back({d,w.dir*(w.free*t)});std::vector<int> met;for(const auto& t:all)if(t.w.stop>=0&&std::find(met.begin(),met.end(),t.w.stop)==met.end())met.push_back(t.w.stop);
   // Those with the shortest first leg first; what is longer already than the best way found so far is not looked at (its answer stays: not out).
   std::vector<double> gone;for(const Way& w:part_)for(double t:{1.,.8,.6,.4})for(V d:dirs)if(std::abs(dot(d,w.dir))<=.9)gone.push_back(w.free*t);
   if(!legs.empty())legs=once(11,24,[&]{std::vector<int> order(legs.size());for(std::size_t k=0;k<order.size();k++)order[k]=int(k);std::stable_sort(order.begin(),order.end(),[&](int a,int b){return gone[a]<gone[b];});
    cells_of(i);std::atomic<std::size_t> next{0};std::atomic<double> least_{1e9};const auto some=[&]{std::vector<int> hint=met;for(std::size_t n;(n=next++)<order.size();){const int k=order[n];Try& l=legs[k];      // hint: what stood in the way last often does so again
     if(gone[k]>least_){l.w={};l.w.dir=l.dir;continue;}
     l.w=way(i,l.dir,need,l.from,1,true,&hint);if(l.w.stop>=0){const auto at=std::find(hint.begin(),hint.end(),l.w.stop);if(at!=hint.end())std::rotate(hint.begin(),at,at+1);else hint.insert(hint.begin(),l.w.stop);}
     if(is_out(l.w,i)){double was=least_;const double now_=gone[k]+l.w.clear;while(now_<was&&!least_.compare_exchange_weak(was,now_)){}}}};
    crew(legs.size(),some);return legs;});
   std::size_t leg=0;for(const Way& w:part_)for(double t:{1.,.8,.6,.4})for(V d:dirs){if(std::abs(dot(d,w.dir))>.9)continue;const Way& b=legs[leg++].w;if(is_out(b,i)&&w.free*t+b.clear<least){least=w.free*t+b.clear;best=w;best.free=best.clear=w.free*t;best.bend=d;best.after=std::min(b.free,b.clear+.04);}}
   // What is in the way is named so that it helps: not what itself waits for this part.
   if(!is_out(best,i)){const auto waits=[&](int k){if(k<0)return false;const Whole& m=whole(i);for(int u:parts[k].users)if(m.has(u)&&attached(u))return true;return false;};
    if(waits(best.stop)){double far_=0;for(const auto& [d,o,w]:all){if(!waits(w.stop)&&w.free>far_){far_=w.free;best=w;}}}}}
  return best;}
 bool is_out(const Way& w,int i)const{return w.after>0||w.free>=std::min(going(i),w.clear+.02);}
 // Whether part u stays where it is when those of `l` go: its other end is open, and screws hold it to something else.
 bool stays_behind(int u,const std::vector<int>& l)const{bool was=false,held=false;for(int j:parts[u].screws){const int o=screws[j].onto;if(o==u)continue;const bool in=std::find(l.begin(),l.end(),o)!=l.end();if(in&&tight(screws[j]))return false;was=was||!tight(screws[j]);held=held||(!in&&tight(screws[j]));}return was&&held;}
 // What still holds a part: a screw through it, or another part that sits on it and on something else.
 Thing holder(int i)const{
  for(int j:parts[i].screws)if(screws[j].onto!=i&&tight(screws[j])&&attached(screws[j].onto)+(screws[j].onto==base(i)))return {screw,j};
  const Whole& w=whole(i);const int b=base(i);for(int m:w.m)for(int u:parts[m].users)if(attached(u)&&base(u)==b&&!w.has(u)&&!stays_behind(u,w.m))return {part,u};
  return {};}
 bool hangs(int i)const{                                // would it stay without hands?
  if(holder(i).kind==screw)return true;if(const int b=base(i);b>=0&&parts[b].where==lying)return true;       // what is pushed onto a part on the mat has nowhere to fall
  const Way w=way(i,{0,-1,0},.05);return w.free<.045;}
 bool gripped(Thing t)const{return i_have(t)||he_has(t);}
 void released(int i){Part& p=parts[i];if(attached(i)&&!hangs(i)&&!holder(i))come_off(i,lying);if(!attached(i)){p.where=lying;p.falls=true;p.quiet=0;p.v=p.w={};}}
 void come_off(int i,Where w){const std::vector<int> all=whole(i).m;const Pose at=pose_of(i);for(int k:all)if(k!=i){parts[k].where=riding;parts[k].root=i;parts[k].version=touch();}
  Part& p=parts[i];p.at=at;p.where=w;p.root=-1;p.version=touch();joints++;}
 // On what a part would go: the base that all it needs share; -3 when they do not, or are not there. who: what is missing.
 int target(int own,int* who_=nullptr)const{int b=-1;bool first=true;for(int n:parts[own].needs){int k=base(n);if(parts[n].where==carried||parts[n].where==lying)k=n;if(!first&&k!=b&&k!=-2&&std::min(k,b)==-1){const int l=std::max(k,b);for(int j:parts[own].screws)if(const int o=screws[j].onto;o!=own&&(o==l||base(o)==l)){k=b=l;break;}}      // half of it lies here: there it can be screwed on
  if(k==-2||(!first&&k!=b)){if(who_)*who_=n;return -3;}b=k;first=false;}return b;}
 // The frame of the car as that base has it, for a part of this group.
 Pose frame_at(int b,int g)const{return b<0?group(g):parts[b].at*inverse(parts[b].seat);}

 // ---------- the body ----------
 V ahead(const Body& b)const{return {std::sin(b.yaw),0,std::cos(b.yaw)};}
 V chest(const Body& b)const{return V{b.x,b.high,b.z}+ahead(b)*b.lean;}
 V shoulder(const Body& b,int h)const{const V f=ahead(b);const V right{-f.z,0,f.x};return chest(b)+right*(h?-is.half:is.half);}      // seen from behind; x is left when z is ahead
 // The back is .5 m long from the hips to the shoulders: who bends over a table keeps the legs straight, who works low goes down in the knees (0 to 1). The same law is in race/pose.js.
 struct Hips {double back,y,knees;};                    // the hips are `back` metres behind the chest
 Hips hips(double high,double lean)const{high/=is.k;lean/=is.k;const double h0=std::min(.44,1.22*lean+.06),knees=std::clamp((std::sqrt(.25-h0*h0)+.93-high)/.66,0.,1.),h=std::min(.44,h0+.4*knees*(1-knees));return {h*is.k,(high-std::sqrt(.25-h*h))*is.k,knees};}
 // As high as the legs allow when the back leans so far.
 double upright(double lean)const{const double h=std::min(.44,1.22*lean/is.k+.06);return (.95+std::sqrt(.25-h*h))*is.k;}
 // Hips, feet, knees and the top of the head; on the board the hips, legs and head lie in a line with the chest, the face up.
 static constexpr double BOARD=.255,SPINE=.49,LEGS=.80;   // height of the shoulders on the board, from them to the hips, and from the hips to the heels, m
 V mixed(const Body& b,V up,V down)const{return b.lie>0?up+(down-up)*b.lie:up;}
 V facing(const Body& b)const{return b.lie>0?unit(ahead(b)*(1-b.lie)+V{0,b.lie,0}):ahead(b);}
 V hip(const Body& b)const{const Hips k=hips(b.high,b.lean);const V c=chest(b),f=ahead(b);return mixed(b,{c.x-f.x*k.back,std::max(.34,k.y),c.z-f.z*k.back},c+f*(SPINE*is.k)-V{0,.03,0});}
 V foot(const Body& b)const{return mixed(b,{b.x,.12,b.z},V{b.x,.12,b.z}+ahead(b)*((SPINE+LEGS)*is.k));}
 V knee(const Body& b)const{const V h=hip(b),f=foot(b);return (h+f)*.5+facing(b)*std::sqrt(std::max(.0009,is.thigh*is.thigh-.25*dot(h-f,h-f)));}
 V crown(const Body& b)const{return mixed(b,eye(b)+V{0,.10,0},eye(b)-ahead(b)*.12);}
 Pose frame(const Body& b)const{const Q q=b.lie>0?rotation({0,1,0},b.yaw)*rotation({1,0,0},-b.lie*pi/2):rotation({0,1,0},b.yaw);return {V{b.x,b.high,b.z}-basis(q)*V{0,is.stands,0},q};}
 // The shoulders go along with the hands: on his feet he bends and steps, on the board he rolls.
 void shift(V g){body.x+=g.x;body.z+=g.z;if(body.lie<.5)body.high=std::clamp(body.high+g.y,is.crouch,upright(body.lean));}
 // The roller board: its middle on the floor, and whether he draws it behind him or lies on it.
 struct {double x=5.55,z=4.3,yaw=0;bool with=false;} board;
 static constexpr double DRAWN=.90;                       // its middle behind his heels, m
 void board_along(){if(body.lie>.5){const V m=chest(body)+ahead(body)*.25;board.x=m.x;board.z=m.z;board.yaw=body.yaw;}else if(board.with){const V m=V{body.x,0,body.z}-ahead(body)*DRAWN;board.x=m.x;board.z=m.z;board.yaw=body.yaw;}}
 // It is the same until something that nobody carries moves.
 struct Plan {std::uint64_t at=0;double beside=0;bool car=false,over=false;std::vector<unsigned char> m;};mutable std::vector<Plan> plans;
 const std::vector<unsigned char>& floor_map(double beside=.20,bool car=true,bool over=true)const{refresh();
  for(const auto& p:plans)if(p.at==ground_&&p.beside==beside&&p.car==car&&p.over==over)return p.m;
  if(plans.capacity()<9)plans.reserve(9);std::size_t k=0;while(k<plans.size()&&!(plans[k].beside==beside&&plans[k].car==car&&plans[k].over==over))k++;if(k==plans.size())plans.emplace_back();plans[k]={ground_,beside,car,over,draw_floor(beside,car,over)};return plans[k].m;}
 std::vector<unsigned char> draw_floor(double beside,bool car,bool over,int skip=-1)const{             // `beside`: how near the feet come to the car; `over`: on his way he steps over what lies low, but he does not stand on it. Cells of 10 cm where feet can stand: 0 free, 1 bent under something, 2 not
  std::vector<unsigned char> m(151*121,0);
  auto fill=[&](V lo,V hi,double r,int v){for(int x=std::max(0,int(std::ceil((lo.x-r+7.5)*10)));x<=std::min(150,int((hi.x+r+7.5)*10));x++)for(int z=std::max(0,int(std::ceil((lo.z-r+6)*10)));z<=std::min(120,int((hi.z+r+6)*10));z++)m[x*121+z]=std::max<int>(m[x*121+z],v);};
  for(const auto& b:room)if(b.stands&&b.lo.y<1.6)fill(b.lo,b.hi,.18,2);
  for(const auto& p:parts){if((!car&&p.where==fitted)||p.where==carried||p.where==away||(skip>=0&&(&p==&parts[skip]||(p.where==riding&&p.root==skip)))||(p.where==riding&&parts[p.root].where==carried)||!p.s.known())continue;V lo{9,9,9},hi{-9,-9,-9};const Pose o=pose(p);
   for(int k=0;k<8;k++){const V c=o.at({k&1?p.s.lo.x:p.s.hi.x,k&2?p.s.lo.y:p.s.hi.y,k&4?p.s.lo.z:p.s.hi.z});lo={std::min(lo.x,c.x),std::min(lo.y,c.y),std::min(lo.z,c.z)};hi={std::max(hi.x,c.x),std::max(hi.y,c.y),std::max(hi.z,c.z)};}
   if(over&&p.where==lying&&hi.y<.45)fill(lo,hi,.05,1);else if(lo.y<.6)fill(lo,hi,p.where==fitted?beside:.13,2);else if(lo.y<1.75)fill(lo,hi,.05,1);}
  for(int x=0;x<151;x++)for(int z=0;z<121;z++)if(x<4||x>146||z<4||z>116)m[x*121+z]=2;
  return m;}
 // Where a thing that is held between two heights would meet something.
 std::vector<unsigned char> air_map(double low,double high,int skip)const{std::vector<unsigned char> m(151*121,0);
  auto fill=[&](V lo,V hi,double r){if(hi.y<low||lo.y>high)return;for(int x=std::max(0,int(std::ceil((lo.x-r+7.5)*10)));x<=std::min(150,int((hi.x+r+7.5)*10));x++)for(int z=std::max(0,int(std::ceil((lo.z-r+6)*10)));z<=std::min(120,int((hi.z+r+6)*10));z++)m[x*121+z]=2;};
  for(const auto& b:room)fill(b.lo,b.hi,.05);
  for(int i=0;i<int(parts.size());i++){const auto& p=parts[i];if(i==skip||p.where==carried||p.where==away||(p.where==riding&&(p.root==skip||parts[p.root].where==carried))||!p.s.known())continue;V lo{9,9,9},hi{-9,-9,-9};const Pose o=pose(p);
   for(int k=0;k<8;k++){const V c=o.at({k&1?p.s.lo.x:p.s.hi.x,k&2?p.s.lo.y:p.s.hi.y,k&4?p.s.lo.z:p.s.hi.z});lo={std::min(lo.x,c.x),std::min(lo.y,c.y),std::min(lo.z,c.z)};hi={std::max(hi.x,c.x),std::max(hi.y,c.y),std::max(hi.z,c.z)};}
   fill(lo,hi,.05);}
  return m;}
 static int cell(double x,double z){return std::clamp(int(std::lround((x+7.5)*10)),0,150)*121+std::clamp(int(std::lround((z+6)*10)),0,120);}
 static V place(int c){return {(c/121)*.1-7.5,0,(c%121)*.1-6};}
 std::vector<double> distances(const std::vector<unsigned char>& m,int from)const{
  static const auto far_=[]{std::array<std::array<double,3>,3> l{};for(int k=1;k<3;k++)for(int s=0;s<3;s++)l[k][s]=.1*std::hypot(1,k-1)*(s==1?2.5:s==2?6:1);return l;}();      // to a neighbour, straight or across, on each kind of ground
  std::vector<double> d(m.size(),1e9);using P=std::pair<double,int>;std::priority_queue<P,std::vector<P>,std::greater<P>> q;d[from]=0;q.push({0,from});
  while(!q.empty()){auto [a,c]=q.top();q.pop();if(a>d[c])continue;const int x=c/121,z=c%121;
   for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){const int u=x+i,v=z+j;if((!i&&!j)||u<0||v<0||u>150||v>120)continue;const int k=u*121+v;if(m[k]==2&&m[c]!=2)continue;
    const double e=a+far_[(i!=0)+(j!=0)][m[k]==1||m[k]==2?m[k]:0];if(e<d[k]){d[k]=e;q.push({e,k});}}}
  return d;}
 // How far it is from here to every place where the toes can stand, and kept as long as the floor and he are the same.
 struct Ways {std::uint64_t at=0;int from=-1;std::vector<double> d;};mutable Ways walked;
 const std::vector<double>& ways(const std::vector<unsigned char>& map,const std::vector<unsigned char>& toes,int from)const{if(walked.at==ground_&&walked.from==from)return walked.d;
  const auto far_=distances(map,from);auto d=far_;for(int c=0;c<int(d.size());c++)if(map[c]==2&&toes[c]!=2){double w=1e9;for(int i=-2;i<=2;i++)for(int j=-2;j<=2;j++){const int u=c/121+i,v=c%121+j;if(u>=0&&v>=0&&u<=150&&v<=120&&map[u*121+v]!=2)w=std::min(w,far_[u*121+v]+.1*std::hypot(i,j));}d[c]=w<1e8?w+.3:1e9;}
  walked={ground_,from,std::move(d)};return walked.d;}
 struct Reach {V p;int hand;};                          // where a wrist has to be; hand -1: either
 // How much metal is in the way of an arm from the wrist to the shoulder. The elbow swings about the line between them, so the arm goes round what it can.
 static constexpr double SWINGS[]={0,.7,-.6,1.3,1.9};
 double bones_hit(V s,V w,int h,double swing_,int skip,double stop=1e9)const{const V e=elbow(w,s,h,swing_);double hit=0;for(int k=0;k<6&&hit<stop;k++){const V p=k<3?w+(e-w)*(.35+.325*k):e+(s-e)*(.28*(k-2));hit+=.7*(std::max(0.,.05-metal(p,.05,skip))+std::max(0.,.04-walls(p,.04)));}return hit;}
 double arm_metal(V from,V to,int h,int skip)const{double least=1e9;for(double t:SWINGS){least=std::min(least,bones_hit(from,to,h,t,skip,least)+.004*std::abs(t));if(least<.02)break;}return least;}
 // The part that legs, back, neck or head would be in: -1 when they are clear.
 int inside(const Body& b,int skip)const{const V c=chest(b),h=hip(b),line[5]={crown(b),c,h,b.lie>0?knee(b):foot(b),foot(b)};
  for(int part_=0;part_<(b.lie>0?4:3);part_++){const V p=line[part_],q=line[part_+1];for(int i=0;i<=8;i++){int who_=-1;const V at=p+(q-p)*(i/8.);if(metal(at,.04,skip,-1,&who_)<.035)return who_;
   if(b.lie>.5&&metal({at.x,.07,at.z},.05,skip,-1,&who_)<.045)return who_;}}return -1;}      // the roller board lies on the ground
 // The part that the arm would have to go through: the middle of a bone lies in it, whichever way the elbow swings. -1: it finds a way.
 int barred(const Body& b,V w,int h,int skip)const{const V s=shoulder(b,h);int by=-1;for(double t:{0.,.35,.7,-.3,-.6,1.,1.3,1.6,1.9}){const V e=elbow(w,s,h,t);bool free_=true;for(int k=1;k<=25&&free_;k++){const double x=k/25.*(is.fore+is.upper);if(x<.10)continue;const V p=x<is.fore?w+(e-w)*(x/is.fore):e+(s-e)*((x-is.fore)/is.upper);int who_=-1;if(metal(p,.018,skip,-1,&who_)<.012){free_=false;if(by<0||t==0)by=who_;}}if(free_)return -1;}return by;}
 double strain(const Body& b,const std::vector<Reach>& l)const{double worst=0;for(const auto& r:l){double d=1e9;for(int h=0;h<2;h++)if(r.hand<0||r.hand==h)d=std::min(d,norm(r.p-shoulder(b,h)));worst=std::max(worst,d);}return worst;}
 // Eyes want to see the work: how much metal is between them and a point.
 V eye(const Body& b)const{const Hips k=hips(b.high,b.lean);const V c=chest(b),f=ahead(b);return mixed(b,c+f*(.135*is.k+.26*k.back)+V{0,.105*is.k+.26*(b.high-k.y),0},c-f*.215+V{0,.085,0});}
 // ---------- the eyes ----------
 // Whoever works wants to see the place of the work and his own hand. What is in sight is asked by rays from the place to the eye, through all metal, what the
 // hands hold and the arms. The body stands so that much of it is in sight; then the head leans a little to the side, up or back for the rest.
 struct Solid {const Shape* s;V x;M T;V c;int who=-1;V back(V p)const{return T*(p-x);}
  // From where to where on a ray its box is nearer than r; false: nowhere. A little too much, never too little.
  bool span(V from,V u,double r,double& t0,double& t1)const{const V a=back(from),b=T*u;r+=1e-6;t0=-1e9;t1=1e9;const double A[3]={a.x,a.y,a.z},B[3]={b.x,b.y,b.z},L[3]={s->lo.x-r,s->lo.y-r,s->lo.z-r},H[3]={s->hi.x+r,s->hi.y+r,s->hi.z+r};
   for(int k=0;k<3;k++){if(std::abs(B[k])<1e-7){if(A[k]<L[k]-1e-5||A[k]>H[k]+1e-5)return false;continue;}double p=(L[k]-A[k])/B[k],q=(H[k]-A[k])/B[k];if(p>q)std::swap(p,q);t0=std::max(t0,p-1e-6);t1=std::min(t1,q+1e-6);}return t0<=t1;}};
 struct Rod {V a,b;double r;
  bool span(V from,V u,double& t0,double& t1)const{const V m=(a+b)*.5-from,w=b-a;const double k=dot(m,u),h=.5*norm(w)+r+1e-6,e=h*h-dot(m,m)+k*k;if(e<0)return false;const double g=std::sqrt(e)+1e-6;t0=k-g;t1=k+g;const V n=cross(u,w);const double nn=dot(n,n),o=std::abs(dot(m,n));return !(nn>1e-9&&o>(r+1e-6)*std::sqrt(nn));}};
 struct Scene {std::vector<Solid> things;std::vector<Rod> arms;mutable int last=-1;};          // last: what stood in the way of the last ray often stands in that of the next
 V nod{},nod_to{},gaze{0,.8,0};double dim=0;double looked=-9;std::vector<V> minded;     // the head beside its place: sideways, up, ahead; what the eyes are on; the place of the work when the hands are not there yet
 std::vector<std::pair<V,double>> goals(const std::vector<V>& minds)const{
  std::vector<std::pair<V,double>> l;const V f=ahead(body);for(V p:minds){const V d=p-chest(body);if(body.lie>.5?d.y>-.1:d.x*f.x+d.z*f.z>.35*std::hypot(d.x,d.z))l.push_back({p,1.2/minds.size()});}      // nobody turns his head round to his back
  if(job.on&&job.screw>=0){const Screw& s=screws[job.screw];const V a=outward(s);if(job.tool>=0){const Tool& k=tools[job.tool];l.push_back({k.at.at({0,k.ext+.02,0}),1});l.push_back({head(s)+a*.004,.4});}else l.push_back({head(s)+a*head_high(s),1});}
  for(int h=0;h<2;h++)if(hands[h].holds||(!l.empty()&&job.on&&job.hand==h)){
   if(const Thing t=hands[h].holds;t.kind==part&&whole(t.i).far>.2){const V m=pose(t).at(whole(t.i).middle);l.push_back({m+unit(eye(body)-m)*whole(t.i).far,.3});continue;}      // of a big thing its front is enough
   V p[4];bones(1,hands[h].grip.bend[1],hands[h].grip.across,hands[h].grip.spread,p);l.push_back({hands[h].x.at(hand_point(h,hands[h].holds.kind==part?V{0,-.05,-.03}:p[1])),l.empty()||!job.on?.5:.3});}
  return l;}
 // Everything that could stand between a place near `c` and eyes near `e`.
 Scene between(V c,V e,double wide,const std::vector<std::pair<int,Pose>>& there={})const{Scene o;const V u=e-c;const double uu=std::max(1e-9,dot(u,u));
  auto put=[&](const Shape& s,const Pose& at,int who){if(!s.known())return;const V m=at.at(s.middle);const double t=std::clamp(dot(m-c,u)/uu,0.,1.);if(norm(m-c-u*t)<s.far+wide)o.things.push_back({&s,at.x,transpose(basis(at.q)),m,who});};refresh();
  for(int i=0;i<int(parts.size());i++){const Part& q=parts[i];if(q.where==away)continue;bool moved=false;for(const auto& [k,at]:there)moved|=whole(k).has(i);if(moved||!q.s.known())continue;
   const Seen& a=seen[i];const double t=std::clamp(dot(a.mid-c,u)/uu,0.,1.);if(norm(a.mid-c-u*t)<q.s.far+wide)o.things.push_back({&q.s,a.x,a.T,a.mid,i});}
  for(const auto& [k,at]:there){const Whole& w=whole(k);for(std::size_t j=0;j<w.m.size();j++)put(parts[w.m[j]].s,j?at*w.rel[j]:at,w.m[j]);}
  for(int h=0;h<2;h++)if(const Thing t=hands[h].holds;t.kind==tool&&!(job.on&&job.tool==t.i))put(tools[t.i].s,tools[t.i].at,-2);
  return o;}
 // The places that a ray asks are always the same, one step after the other; those that lie outside the box of a thing need no question.
 static bool stops(const Solid& s,V from,V u,double free,double l){double a,b;if(!s.span(from,u,.05,a,b)||a>l||b<free)return false;double t=free;while(t+.045<a)t+=.045;
  for(;t<l-.02&&t<=b;){const V q=s.back(from+u*t);if(s.s->beside(q,.05)){t+=.045;continue;}const double g=s.s->gap(q,.10);if(g<.004)return true;t+=std::clamp(g-.003,.005,.095);}return false;}
 bool hidden(const Scene& o,V from,V eye,double free=.03,int* who=nullptr)const{const V d=eye-from;const double l=norm(d);const V u=d*(1/l);
  for(const auto& r:o.arms){double a,b;if(!r.span(from,u,a,b))continue;const V w=r.b-r.a;double t=free+.04;while(t+.02<a)t+=.02;for(;t<l-.03&&t<=b;t+=.02){const V p=from+u*t;const double k=std::clamp(dot(p-r.a,w)/std::max(1e-9,dot(w,w)),0.,1.);if(norm(p-r.a-w*k)<r.r){if(who)*who=-3;return true;}}}
  const auto near_=[&](const Solid& s){const double t=std::clamp(dot(s.c-from,u),0.,l);const V e=s.c-from-u*t;return norm(e)<s.s->far;};
  if(!who&&o.last>=0){const Solid& s=o.things[o.last];if(near_(s)&&stops(s,from,u,free,l))return true;}
  for(int i=0;i<int(o.things.size());i++){const Solid& s=o.things[i];if((!who&&i==o.last)||!near_(s)||!stops(s,from,u,free,l))continue;if(who)*who=s.who;o.last=i;return true;}
  return false;}
 double unseen(const Scene& o,const std::vector<std::pair<V,double>>& l,V eye,double most=9)const{double v=0;for(const auto& [p,w]:l)if(hidden(o,p,eye)){v+=w;if(v>=most)break;}return v;}
 // How much of a part the eyes see from here, through all that stands around it: the share of looks at its surface that meet this part first. The head leans a little for it, as it does at work.
 // `most`: only whether it is more than that share, which is known sooner; then 1 or 0.
 double shown(int i,double most=-1)const{const Shape& s=parts[i].s;if(s.skin.empty())return 1;const Pose at=pose(parts[i]);const V c=at.at(s.middle);const std::size_t step=std::max<std::size_t>(1,s.skin.size()/60);int all=0,seen=0;const Scene o=between(c,eye(body),s.far+.2);
  auto met=[&](const Solid& q,V from,V u,double l){const double t0=dot(q.c-from,u);if(norm(q.c-from-u*std::clamp(t0,0.,l))>q.s->far+.01)return 9.;double a,b;if(!q.span(from,u,.05,a,b))return 9.;double t=std::max(0.,t0-q.s->far-.01);while(t+.045<a)t+=.045;for(;t<l+.004&&t<=b;){const V x=q.back(from+u*t);if(q.s->beside(x,.05)){t+=.045;continue;}const double g=q.s->gap(x,.10);if(g<.004)return t;t+=std::clamp(g-.003,.003,.095);}return 9.;};
  const int points=int((s.skin.size()+step-1)/step);
  for(std::size_t k=0;k<s.skin.size();k+=step){if(most>=0){if(double(seen)/points>most)return 1;if(double(seen+points-all)/points<=most)return 0;}all++;const V p=at.at(s.skin[k]);for(V n:{V{},V{.13,0,0},V{-.13,0,0},V{0,.06,.08}}){const V e=beside_eye(body,n),d=p-e;const double l=norm(d);const V u=d*(1/l);double own=l;
    // What stops the last look before the box round the part stops this one too, wherever the part itself begins.
    if(o.last>=0){double begin=l;for(const Solid& q:o.things)if(double a,b;q.who==i&&q.span(e,u,.05,a,b))begin=std::min(begin,a);if(met(o.things[o.last],e,u,begin-.004)<9)continue;}
    for(const Solid& q:o.things)if(q.who==i)own=std::min(own,met(q,e,u,l));
    bool free_=o.last<0||met(o.things[o.last],e,u,own-.004)>=9;for(int j=0;j<int(o.things.size())&&free_;j++){const Solid& q=o.things[j];if(q.who!=i&&j!=o.last&&met(q,e,u,own-.004)<9){free_=false;o.last=j;}}if(free_){seen++;break;}}}
  if(most>=0)return double(seen)/all>most;return double(seen)/all;}
 // The same question is asked more than once while nothing moves.
 struct Asked {double time=-1,most=0;std::uint64_t mark=0;Body from{};bool on=false,yes=false;int tool=-1;Thing held[2]{};};mutable std::vector<Asked> asked;
 bool shows(int i,double most)const{if(asked.size()!=parts.size())asked.assign(parts.size(),Asked());Asked& a=asked[i];const Asked now{time,most,moves,body,job.on,false,job.tool,{hands[0].holds,hands[1].holds}};
  const bool same=a.time==now.time&&a.most==most&&a.mark==now.mark&&a.on==now.on&&a.tool==now.tool&&a.held[0]==now.held[0]&&a.held[1]==now.held[1]&&a.from.x==body.x&&a.from.z==body.z&&a.from.yaw==body.yaw&&a.from.high==body.high&&a.from.lean==body.lean&&a.from.lie==body.lie;
  if(!same){a=now;a.yes=shown(i,most)>0;}return a.yes;}
 // The same for many parts at once. Each is worked out by itself and only reads what is here; the answers wait in `asked`.
 void show(const int* l,int n,double most)const{
  if(n<1)return;shows(l[0],most);std::atomic<int> next{1};const auto some=[&]{for(int k;(k=next++)<n;)shows(l[k],most);};
  crew(n/4,some);}
 std::vector<Rod> my_arms(const Body& b)const{std::vector<Rod> l;for(int h=0;h<2;h++){const V w=wrist(hands[h].x),s=shoulder(b,h),e=elbow(w,s,h,swing[h]);l.push_back({w,e,.045});l.push_back({e,s,.055});l.push_back({w,hands[h].x.at({0,.03,0}),.034});}return l;}
 V beside_eye(const Body& b,V n)const{const V f=ahead(b);return eye(b)+V{-f.z,0,f.x}*n.x+V{0,n.y,0}+f*n.z;}
 V eyes()const{const V e=beside_eye(body,nod),d=unit(gaze-e);const double low=std::clamp(-d.y,0.,1.);return e+ahead(body)*(.075*low)-V{0,.03*low,0};}      // the head bends down to what lies low
 void look_about(double dt){
  if(time-looked>.22){looked=time;const auto l=goals(minded);
   if(l.empty()){nod_to={};dim=0;gaze=body.lie>.5?chest(body)+V{0,.8,0}:chest(body)+ahead(body)*.6-V{0,.35,0};}
   else{V c{};double all=0;for(const auto& [p,w]:l){c+=p*w;all+=w;}c=c*(1/all);gaze=c;for(int h=0;h<2;h++)if(const Thing t=hands[h].holds;t.kind==part&&!job.on&&whole(t.i).far>.2){const V e=eye(body);if(const double near_=norm(c-e);near_<.4)gaze=c+unit(pose(t).at(whole(t.i).middle)-e)*(.4-near_);}      // what is right before the nose is looked at, not past
    Scene o=between(c,eye(body),.30);o.arms=my_arms(body);double least=1e9;V best{};
    static const std::vector<V> list=[]{std::vector<V> l;for(double z:{0.,-.10,.08})for(double y:{0.,.06,-.08})for(double x:{0.,.07,-.07,.13,-.13})l.push_back({x,y,z});return l;}();
    for(V n:list){double v=.9*norm(n)+.8*norm(n-nod_to);if(v>=least)continue;const V e=beside_eye(body,n);for(const auto& s:o.things)if(norm(s.c-e)<s.s->far+.12){const V q=s.back(e);if(!s.s->beside(q,.12))v+=20*std::max(0.,.12-s.s->gap(q,.12));}
     if(v<least)v+=unseen(o,l,e,least-v);if(v<least){least=v;best=n;}}
    nod_to=best;dim=unseen(o,l,eyes())/all;}}
  nod+=(nod_to-nod)*(1-std::exp(-dt*6));}
 // Where somebody stands who wants to see the hands and the work: found by the same rays, past the car, the thing in the hands and the mechanic himself. Never from
 // behind his back while the hands work. The page asks for it when the picture is beside the hands.
 struct {double yaw=.9,pitch=.3,dist=1.9;} view;double viewed=-9;int shut_=0;V view_at{};double view_far=0;
 std::vector<Rod> my_body(const Body& b)const{auto l=my_arms(b);const V c=chest(b),f=ahead(b),hip=this->hip(b),right{-f.z,0,f.x},e=eyes();
  l.push_back({hip,c,.16});l.push_back({c-right*.13,c+right*.13,.09});l.push_back({c+V{0,.10,0},e-f*.09-V{0,.02,0},.10});
  for(double s:{-1.,1.}){const V foot=this->foot(b)-V{0,.04,0}+right*(.12*s),knee=(hip+foot)*.5+facing(b)*std::sqrt(std::max(.0009,is.thigh*is.thigh-.25*dot(hip-foot,hip-foot)));l.push_back({hip,knee,.09});l.push_back({knee,foot,.07});}return l;}
 // How much of a picture taken from c his own back, legs and arms fill, in front of what is to be seen.
 double myself(const Scene& o,V at,V c,double cost,double least)const{const V d=at-c;const double far=norm(d);const V u=d*(1/far),x=unit(cross(u,V{0,1,.01})),y=cross(x,u);int n=0;constexpr int all=16;
  static const auto star=[]{std::array<std::array<double,2>,all> l;for(int i=0;i<all;i++){const double a=i*2.4,r=.42*std::sqrt((i+.5)/all);l[i]={r*std::cos(a)*1.3,r*std::sin(a)};}return l;}();
  for(int i=0;i<all;i++){const V w=unit(u+x*star[i][0]+y*star[i][1]);
   for(const auto& q:o.arms){double a_,b_;if(q.r<.06||!q.span(c,w,a_,b_))continue;const V m=q.b-q.a;bool hit=false;double t=.05;while(t+.05<a_)t+=.05;for(;t<far*.95&&t<=b_&&!hit;t+=.05){const V p=c+w*t;const double k=std::clamp(dot(p-q.a,m)/std::max(1e-9,dot(m,m)),0.,1.);hit=norm(p-q.a-m*k)<q.r;}if(hit){n++;break;}}
   if(cost+2.2*(double(n)/all)>=least)break;}      // too much already
  return double(n)/all;}
 void look_on(){
  if(time-viewed<.45)return;viewed=time;const bool works=(job.on||hands[0].holds||hands[1].holds||!todo.empty())&&norm(gaze-chest(body))<1.1;auto l=goals(minded);V at=gaze;
  if(!works||l.empty()){l={{chest(body),1},{hands[0].x.x,.5},{hands[1].x.x,.5}};at={body.x,body.high-.35,body.z};}
  const double far=works?1.6:3;Scene o=between(at,at,far+.2);o.arms=my_body(body);double all=0;for(const auto& g:l)all+=g.second;
  const double back=std::atan2(body.x-at.x,body.z-at.z),open=std::atan2(at.x*1.6,at.z*.8);struct Spot {double yaw,pitch,dist,cost;V c;};std::vector<Spot> spots;const V face=job.on&&job.screw>=0?outward(screws[job.screw]):V{};
  auto put=[&](double yaw,double pitch,double dist,double less){const V c=at+V{std::sin(yaw)*std::cos(pitch),std::sin(pitch),std::cos(yaw)*std::cos(pitch)}*dist;if(std::abs(c.x)>6.8||std::abs(c.z)>5.4||c.y<.18||c.y>3.6)return;
   double v=-less+.4*std::abs(std::remainder(yaw-view.yaw,2*pi))+.6*std::abs(pitch-.34)+.4*(far-dist)+.5*(1-std::cos(yaw-open));if(norm(face)>.5)v+=.5*(1-dot(unit(c-at),face));if(works)v+=20*std::max(0.,std::cos(yaw-back)-.80);spots.push_back({yaw,pitch,dist,v,c});};
  double least=1e9;Spot best{view.yaw,view.pitch,view.dist,0,{}};const auto choose=[&](double air){const auto later=[](const Spot& a,const Spot& b){return a.cost>b.cost;};std::make_heap(spots.begin(),spots.end(),later);      // most often the first few settle it, so they are not all sorted
   for(auto end=spots.end();end!=spots.begin();){std::pop_heap(spots.begin(),end,later);const Spot& s=*--end;if(s.cost>=least)break;if(std::any_of(o.arms.begin(),o.arms.end(),[&](const Rod& q){const V m=q.b-q.a;return norm(s.c-q.a-m*std::clamp(dot(s.c-q.a,m)/std::max(1e-9,dot(m,m)),0.,1.))<q.r+.08;}))continue;double v=s.cost;const double dark=unseen(o,l,s.c,all*(least-v)/6*(1+1e-9));if(v+6*dark/all>=least+1e-9)continue;if(works)v+=2.2*myself(o,at,s.c,s.cost,least);if(v>=least)continue;v+=6*dark/all;if(v<least&&metal(s.c,.05)>=air){least=v;best=s;}}
   spots.clear();return least-best.cost;};
  // A hand that swings back and forth hides itself now and then: nobody walks round for that.
  const bool well=unseen(o,l,at+V{std::sin(view.yaw)*std::cos(view.pitch),std::sin(view.pitch),std::cos(view.yaw)*std::cos(view.pitch)}*view.dist)/all<.45&&std::none_of(o.arms.begin(),o.arms.end(),[&](const Rod& q){const V p=at+V{std::sin(view.yaw)*std::cos(view.pitch),std::sin(view.pitch),std::cos(view.yaw)*std::cos(view.pitch)}*view.dist,m=q.b-q.a;return norm(p-q.a-m*std::clamp(dot(p-q.a,m)/std::max(1e-9,dot(m,m)),0.,1.))<q.r+.05;});if(well)shut_=0;else shut_++;
  // Most often it stays as it is, and that is known without looking at any other place: only the view that he has costs less than nothing (the .35 that it is given for a start).
  if(!well&&shut_<3&&view_far==far)return;put(view.yaw,view.pitch,view.dist,.35);
  if(well&&norm(at-view_at)<.25&&view_far==far){choose(.035);if(least<=-.1){view_at=at;view.yaw=std::remainder(view.yaw,2*pi);}return;}
  for(int i=0;i<24;i++)for(double pitch:{-.5,-.2,.05,.34,.62,.95,1.25})for(double share:{1.,.62,.40})put(back+i*pi/12,pitch,far*share,0);
  // Nothing from outside: then from close by, in the opening where the hands are.
  if(choose(.035)>1.5){for(int i=0;i<24;i++)for(double pitch:{-.75,-.5,-.25,0.,.25,.5,.75,1.,1.3})for(double dist:{.30,.40,.50})put(back+i*pi/12,pitch,dist,0);choose(.022);}
  view_at=at;view_far=far;
  view.yaw=std::remainder(best.yaw,2*pi);view.pitch=best.pitch;view.dist=best.dist;}
 int darkness(const Body& b,V at,int skip)const{const V eye=this->eye(b),look=at-eye;const double l=norm(look);int n=0;for(double d=.06;d<l-.05;){const double g=metal(eye+look*(d/l),.08,skip);n+=g<.007;d+=g<.007?.045:std::max(.006,g-.004);}return n;}      // from surface to surface, for a panel is thin
 std::optional<V> see;V facing_{};                                   // the point of the work, when it is not where the hands are
 // A place to stand from which all wrists are in reach, the body is not in the metal and the arms pass it. False when there is none.
 bool stand(std::vector<Reach> l,Body& best,int skip=-1){
  if(l.empty())return true;const auto [ok,b]=once(1,2,[&]{Body b=best;V c{};for(const auto& r:l)c+=r.p*(1./l.size());look_round(c,1.9);const bool ok=stance(l,b,skip);around.reset();return std::pair<bool,Body>(ok,b);});best=b;return ok;}
 // On the board: the same man `s` metres further to his feet; how far he has to roll that way until he has free air over him and can sit up, -1 when he meets something;
 // and whether the way between two places is free.
 Body moved(Body b,double s)const{const V f=ahead(b);b.x+=f.x*s;b.z+=f.z*s;return b;}
 std::vector<Body> trail;                              // where he lay one after the other since he went under: the way back when there is no straight way out
 double came_in=-1;                                   // how far out he sat down when he went under
 double out_from_under(const Body& b,const std::vector<unsigned char>& low,double known=9)const{if(low.empty())return -1;const V feet=foot(b),head_=chest(b)-ahead(b)*.45;      // where he lies already there is room for him
  const auto free_=[&](V p){if(low[cell(p.x,p.z)]!=2)return true;if(b.lie<.5||body.lie<.5||std::hypot(b.x-body.x,b.z-body.z)>.05||std::abs(std::remainder(b.yaw-body.yaw,2*pi))>.1)return false;const V e=V{feet.x-head_.x,0,feet.z-head_.z},r{p.x-head_.x,0,p.z-head_.z};const double u=std::clamp(dot(r,e)/std::max(.01,dot(e,e)),0.,1.);return norm(r-e*u)<.3;};
  for(double s=0;s<4.2;s+=.1){const Body q=moved(b,s);const V f=ahead(b),c=chest(q);bool clear=true;for(double u:{-.45,0.,.49,.9,1.29}){const V p=c+f*(u*is.k);if(!free_(p))return -1;for(double w:{-.2,.2}){const V r=p+V{-f.z,0,f.x}*w;if(!free_(r))return -1;}}
   for(double u:{-.3,.1,.5,.9,1.3,1.7}){const V p=c+f*u;clear=clear&&metal({p.x,1.2,p.z},.45)>.44&&metal({p.x,.5,p.z},.30)>.29;}if(clear||s>known-1e-6)return s;}
  return -1;}
 bool rolls(const Body& a,const Body& b,int skip)const{if(std::abs(std::remainder(a.yaw-b.yaw,2*pi))>.4)return false;const double l=std::hypot(a.x-b.x,a.z-b.z);const int n=int(l/.12)+1;for(int i=0;i<=n;i++){Body q=b;q.x=a.x+(b.x-a.x)*i/n;q.z=a.z+(b.z-a.z)*i/n;if(inside(q,skip)>=0)return false;}return true;}
 std::vector<V> sought;                                   // places of a thing that he only wants to look at: his hands need not get there, his eyes do
 bool stance(std::vector<Reach> l,Body& best,int skip){
  if(!unheld)kept=-1;if(l.empty())return true;V t{};for(const auto& r:l)t+=r.p*(1./l.size());
  const std::size_t aim=l.size();for(int h=0;h<2;h++)if(!unheld&&anchored(h)&&std::none_of(l.begin(),l.end(),[&](const Reach& r){return r.hand==h||r.hand<0;}))l.push_back({wrist(hands[h].x),h});   // a hand that holds on to the car stays there
  std::vector<std::pair<V,double>> goals_;if(!sought.empty())for(V p:sought)goals_.push_back({p,1./sought.size()});else if(see)goals_.push_back({*see,1});else for(V p:minded)goals_.push_back({p,1./minded.size()});Scene before_me;if(!goals_.empty()){V c{};for(const auto& g:goals_)c+=g.first*g.second;before_me=between(c,c,.9,bulk.empty()?bulk:std::vector<std::pair<int,Pose>>{bulk.back()});}
  double least=1e9;const auto map=floor_map(),toes=floor_map(.08,true,false);const auto& d=ways(map,toes,cell(body.x,body.z));
  // Who works stands closer than who walks past: with the toes at the sill.
  std::vector<unsigned char> low;if(t.y<BOARD+is.reach)low=floor_map(.1,false,false);
  const bool only=!sought.empty();
  // The cheap part of what a place costs: the reach, the way there, knees and back. go_: the way there.
  auto cheap=[&](const Body& b,double& go_)->double{go_=0;if(mate&&std::hypot(b.x-mate->body.x,b.z-mate->body.z)<.45)return 1e9;
   const double s=only?.45:strain(b,l);if(s>is.reach-.03)return 1e9;
   const bool here=std::hypot(b.x-body.x,b.z-body.z)<.02&&(b.lie>.5)==(body.lie>.5);
   if(b.lie>.5){if(!here){if(body.lie>.5&&rolls(body,b,skip))go_=.35+.35*std::hypot(b.x-body.x,b.z-body.z);else{const double s_=out_from_under(b,low);if(s_<0||!rolls(moved(b,s_),b,skip))return 1e9;const V p=foot(moved(b,s_));const double way_=d[cell(p.x,p.z)];if(way_>1e8)return 1e9;go_=1.8+.35*way_;}}}
   else if(!here){const int c=cell(b.x,b.z);if(toes[c]==2||d[c]>1e8)return 1e9;go_=.35+.35*d[c]+(body.lie>.5?1.5:0);}
   const Hips k=b.lie>.5?Hips{0,0,0}:hips(b.high,b.lean);if(k.y>.951*is.k)return 1e9;
   return go_+.8*k.knees+1.1*std::max(0.,b.lean-.1)+2*std::max(0.,s-.52)+2*std::max(0.,.30-s);};
  // And all of it. It is given up as soon as it comes to `least`.
  auto cost=[&](const Body& b,double v,double go_,double least,Scene& before_me)->double{if(v>=least)return v;
   const bool here=std::hypot(b.x-body.x,b.z-body.z)<.02&&(b.lie>.5)==(body.lie>.5);
   const V c0=chest(b),f=ahead(b),hip=this->hip(b);
   v+=25*std::max(0.,.13-metal(b.lie>.5?crown(b):c0+V{0,.24,0}+f*.06,.13,skip));if(v>=least)return v;
   for(double q:{0.,.45,.8}){const V p=c0+(hip-c0)*q;v+=20*std::max(0.,.14-metal(p,.14,skip))+20*std::max(0.,.12-walls(p,.12));if(v>=least)return v;}
   if(!only)for(const auto& r:l){double a=1e9;for(int h=0;h<2;h++)if(r.hand<0||r.hand==h)a=std::min(a,arm_metal(shoulder(b,h),r.p,h,skip));v+=14*a;}
   v+=crowded(b);if(v>=least)return v;
   if(v<least&&(inside(b,skip)>=0||(b.lie>.5&&!here&&go_>1.7&&!rolls(moved(b,out_from_under(b,low)),b,skip))))v+=14;if(v>=least)return v;      // nobody stands in metal
   const V e=eye(b);v+=25*std::max(0.,.12-metal(e,.12,skip));if(only)v+=4*std::max(0.,.40-norm(e-t))+.8*std::max(0.,norm(e-t)-.7);if(see)v+=2.4*std::max(0.,.60-dot(phys::unit(e-*see),facing_))+4*std::max(0.,.42-norm(e-*see));      // the head stays out of the metal, and looks at a screw from in front if it can
   if(v>=least)return v;const int dark=darkness(b,see?*see:t,skip);if(dark)v+=(see?.4:.25)+.06*std::min(8,dark);
   if(v<least&&!goals_.empty()){before_me.arms.clear();for(const auto& r:l)if(r.hand>=0){const V s=shoulder(b,r.hand),e=elbow(r.p,s,r.hand);before_me.arms.push_back({r.p,e,.045});before_me.arms.push_back({e,s,.055});}
    double w=1e9;for(V n:{V{0,0,0},V{.10,0,0},V{-.10,0,0},V{0,.06,-.08}}){const double k=only?20:6,most=(std::min(w,least-v)-2*norm(n))/k+1e-9;if(most<=0)continue;const double u=unseen(before_me,goals_,beside_eye(b,n),most);if(u<most)w=std::min(w,2*norm(n)+k*u);}v+=w;}      // no longer than it can still be the best
   if(!only)for(const auto& r:l){if(v>=least)return v;bool way_=false;for(int h=0;h<2&&!way_;h++)if((r.hand<0||r.hand==h)&&norm(r.p-shoulder(b,h))<is.reach)way_=barred(b,r.p,h,skip)<0;if(!way_)v+=9;}      // an arm does not go through metal, however well he would see
   return v;};
  // Bent so far ahead that he would fall over his toes he needs something before the hips or under the chest to lie on.
  auto rests=[&](const Body& b){const V c=chest(b),h=hip(b);for(double q:{.25,.45,.65,.85})if(metal(c+(h-c)*q,.17,skip)<.16)return true;return false;};
  auto consider=[&](const Body& b){if(b.lean>.65&&!rests(b))return;double go_{};const double v=cost(b,cheap(b,go_),go_,least,before_me);if(v<least){least=v;best=b;}};
  if(skip>=0)whole(skip);for(const auto& [i,at]:bulk)whole(i);      // worked out before several threads ask
  consider(body);const double aside=aim>1||l[0].hand<0?0:l[0].hand?-.12:.12;       // the shoulder of the working hand before the work
  double wide=0;for(std::size_t i=0;i<aim;i++)wide=std::max(wide,std::hypot(l[i].p.x-t.x,l[i].p.z-t.z));wide=std::max(0.,wide-.18);      // hands further apart than the shoulders reach outwards too, and he has to be that much closer
  // First with the work before him. If that way goes through metal: beside him too, and with the chest far ahead over a sill or into an opening.
  // The best is the first of the cheapest in this order: high before low, upright before bent. To find it soon, those that look cheap are worked out first, and most others then need no second look.
  // Far bent ones count only as long as nothing before them came down to `good`.
  constexpr double good=2.5;struct Try {Body b;double v,go_;int at;bool bent;};static thread_local std::vector<Try> all_;static thread_local std::vector<int> soon_;static thread_local std::vector<double> known_;auto& all=all_;auto& soon=soon_;auto& known=known_;      // kept, for there are thousands of them each time; by reference, so that the crew sees these and not its own
  static constexpr double NEAR[]={.26,.38,.50},LOOK[]={.30,.50,.75,1.0};const double *radii=sought.empty()?NEAR:LOOK,*rest_=radii+(sought.empty()?3:4);
  for(double beside:{0.,.32,-.32}){if(beside!=0&&least<good)break;
   const bool open_=least>good;all.clear();soon.clear();int count_=0,first=-1;      // first: which of these is the best one so far, -1 one from before
   for(double high:{1.42,1.32,1.2,1.1,.92,.74,.60,.48})for(double lean:{.05,.22,.42,.62,.80})if((high>.65||lean>.3)&&(lean<.5||open_)&&(lean<.7||high>.95))for(int k=0;k<24;k++)for(const double* r_=radii;r_<rest_;r_++){const double r=*r_;
    Body b=body;b.lie=0;b.yaw=k*pi/12;b.high=high*is.k;b.lean=lean;const V f=ahead(b);const double up=t.y-b.high,r2=!sought.empty()?r:std::min(r,std::sqrt(std::max(.004,(is.reach-.045)*(is.reach-.045)-up*up-wide*wide)));const double by=aside+beside;b.x=t.x-f.x*(r2+lean)+f.z*by;b.z=t.z-f.z*(r2+lean)-f.x*by;
    count_++;if(std::abs(up)>=(sought.empty()?.57:1.1))continue;double go_{};const double v=cheap(b,go_);if(v<least)all.push_back({b,v,go_,count_,lean>=.5});}
   // A tie goes to the one that comes first.
   const auto limit=[&](const Try& q){return first>=0&&q.at<first?std::nextafter(least,1e10):least;};
   const auto full=[&](Try& q,double most,Scene& o){return q.b.lean>.65&&!rests(q.b)?1e9:cost(q.b,q.v,q.go_,most,o);};
   const auto take=[&](const Try& q,double v){if(v<limit(q)){least=v;best=q.b;first=q.at;}};
   const auto cheaper=[&](int i,int j){return all[i].v<all[j].v||(all[i].v==all[j].v&&i<j);};
   int start=-1;for(int i=0;i<int(all.size());i++)if(!all[i].bent&&(start<0||all[i].v<all[start].v))start=i;
   // The best of them is the same in whatever order they are tried, so a crew can do it; the cheapest one alone, for then most others are out at once.
   known.assign(all.size(),-1);std::mutex door;std::atomic<std::size_t> next{0};
   const auto one=[&](int i,Scene& o){Try& q=all[i];double most;{const std::lock_guard<std::mutex> in(door);if(q.v>least)return false;most=limit(q);}
    const double v=full(q,most,o);if(v<most){const std::lock_guard<std::mutex> in(door);known[i]=v;take(q,v);}return true;};
   if(start>=0&&one(start,before_me)){
    for(int i=0;i<int(all.size());i++)if(!all[i].bent&&i!=start&&all[i].v<=least)soon.push_back(i);std::sort(soon.begin(),soon.end(),cheaper);
    crew(soon.size()/4,[&]{Scene o=before_me;for(std::size_t k;(k=next++)<soon.size()&&one(soon[k],o);){}});}
   // Most often no bent one is better than that, and then their order does not matter either.
   bool better=false;if(open_){soon.clear();for(int i=0;i<int(all.size());i++)if(all[i].bent&&all[i].v<limit(all[i]))soon.push_back(i);std::sort(soon.begin(),soon.end(),cheaper);std::atomic<std::size_t> next_{0};std::atomic<bool> found{false};
    crew(soon.size()/4,[&]{Scene o=before_me;for(std::size_t k;!found&&(k=next_++)<soon.size();){Try& q=all[soon[k]];const double most=limit(q);if(full(q,most,o)<most)found=true;}});better=found;}
   if(better)for(int i=0;i<int(all.size());i++){Try& q=all[i];const double just=std::nextafter(good,9.);
    if(q.bent){const double most=std::max(just,limit(q)),v=q.v<most?full(q,most,before_me):1e9;if(v<most)take(q,v);if(v<just){int j=i;while(j+1<int(all.size())&&all[j+1].bent&&all[j+1].b.high==q.b.high&&all[j+1].b.lean==q.b.lean){Try& u=all[++j];const double m=limit(u);const double w=u.v<m?full(u,m,before_me):1e9;take(u,w);}break;}}
    else if(q.v<just&&(known[i]>=0?known[i]:full(q,just,before_me))<just){break;}}
  }
  // Under the car, on his back on the roller board.
  if(least>2&&t.y>BOARD+.05&&t.y<BOARD+is.reach-.045){std::vector<Body> l_;for(int k=0;k<24;k++)for(double along:{.32,.18,.04,-.10})for(double by:{0.,.2,-.2}){Body b=body;b.lie=1;b.high=BOARD;b.lean=0;b.yaw=k*pi/12;const V f=ahead(b);b.x=t.x-f.x*along+f.z*(aside+by);b.z=t.z-f.z*along-f.x*(aside+by);l_.push_back(b);}
   std::mutex door;std::atomic<int> next{0};int first=-1;
   crew(l_.size()/8,[&]{Scene o=before_me;for(int i;(i=next++)<int(l_.size());){double go_{},most;const double v0=cheap(l_[i],go_);{const std::lock_guard<std::mutex> in(door);most=first>=0&&i<first?std::nextafter(least,1e10):least;}
    const double v=cost(l_[i],v0,go_,most,o);if(v<most){const std::lock_guard<std::mutex> in(door);if(v<(first>=0&&i<first?std::nextafter(least,1e10):least)){least=v;best=l_[i];first=i;}}}});}
  if(least<1e8)return true;
  // No place to stand: would there be one if the hand let go that holds on to the car?
  if(!unheld&&l.size()>aim){const int h=l.back().hand;Body b=body;l.resize(aim);unheld=true;if(stance(l,b,skip))kept=h;unheld=false;}
  return false;}
 int kept=-1;bool unheld=false;                         // the hand that keeps him from getting there
 bool near_enough(const std::vector<Reach>& l,int skip)const{if(strain(body,l)>is.reach-.05)return false;for(const auto& r:l)for(int h=0;h<2;h++)if(r.hand==h&&arm_metal(shoulder(body,h),r.p,h,skip)>.05)return false;
  const V t=l[0].p-V{body.x,0,body.z},f=ahead(body);return body.lie>.5?l[0].p.y>BOARD:t.x*f.x+t.z*f.z>.05;}
 bool anchored(int h)const{const Thing t=hands[h].holds;return t.kind==control||(t.kind==part&&attached(t.i));}
 bool busy_hand(int h)const{return bool(hands[h].holds);}
 // Where carried things are held in front of the body, in its frame.
 Pose rest(int h)const{const double s=h?1:-1;return {{s*.27,.86*is.k,.12},rotation({1,0,0},pi)*rotation({0,1,0},-s*1.2)};}
 // An arm that has nothing to do hangs down; who goes down in the knees lays the hand on the thigh, just above the knee. In the frame of the body.
 Pose at_ease(int h)const{const Pose hangs=rest(h);if(body.lie>(mate?.06:.01))return hangs;const Pose f=frame(body);const double u=ease((.42-f.at(hangs.x).y)/.22)*(mate?ease((.06-body.lie)/.05):1);if(u<=0)return hangs;
  const double s=h?1:-1;const V go=facing(body),side{-go.z*s,0,go.x*s},k=knee(body),up=unit(hip(body)-k),down{0,-1,0},y=unit(go*.8-up*.35+side*-.25),z=unit(down-y*dot(down,y));
  const Pose on=inverse(f)*Pose{k+side*.12+up*.07+V{0,.075+PALM,0},quaternion({cross(y,z),y,z})};return {hangs.x+(on.x-hangs.x)*u,part_way(hangs.q,on.q,u)};}
 std::map<int,Pose> held_from,held_to;                  // things in the body's frame while it walks: key kind*100000+i, or -1-h for an empty hand
 double held_time=0;
 static int key(Thing t){return t.kind*100000+t.i;}
 bool flat_=false;                                       // the thing keeps lying as he rises with it
 // A hand in front of the body that holds something light: the forearm ahead, the palm inward. In the frame of the body.
 Pose in_hand(int h)const{const double s=h?1:-1;const Pose f=frame(body);Pose x{f.at({s*.27,.97*is.k,.24}),f.q};for(int k=0;k<4;k++){const V w=wrist(x),y=unit(w-elbow(w,shoulder(body,h),h,swing[h])),in_=f.turn({-s,0,0}),z=unit(in_-y*dot(in_,y));x.q=quaternion({cross(y,z),y,z});}return inverse(f)*x;}
 Pose carry(Thing t)const{
  if(const int h=hands[0].holds==t?0:1;hands[h].holds==t&&!(hands[1-h].holds==t)&&(t.kind!=part||(whole(t.i).mass<2&&whole(t.i).far<.15)))return in_hand(h)*inverse(hands[h].rel);
  if(t.kind==part){const Whole& p=whole(t.i);const bool two=hands[0].holds==t&&hands[1].holds==t;const Pose now=inverse(frame(body))*parts[t.i].at;const double wide=std::min(.45,p.far);
   Pose c{{two?0:hands[0].holds==t?-.18:.18,1.08*is.k-.25*wide,.30+wide*.55},now.q};
   if(const int k=thin(t.i);two&&k>=0){const V a=now.turn(k==0?V{1,0,0}:k==1?V{0,1,0}:V{0,0,1});V to=std::abs(a.z)>.05?V{0,0,a.z>0?1.:-1.}:V{0,0,a.y>0?-1.:1.};const V n=cross(a,to);const double s=norm(n);if(s>1e-6)c.q=normalized(rotation(n*(1/s),std::atan2(s,dot(a,to)))*now.q);c.x={0,.98*is.k,.24+wide*.55};if(flat_){c.q=now.q;c.x={0,.95*is.k,.38};}}
   c.x=c.x-basis(c.q)*p.middle;return c;}
  if(t.kind==tool){const double s=hands[0].holds==t?-1:1;const Tool& k=tools[t.i];const double l=k.axial?0:k.lever;       // the head forward and low, the handle back
   const Q q=frame_yz({0,1,.25},{0,.15,-1});return {V{s*.27,.93*is.k,.16}-basis(q)*V{0,k.neck,l},q};}
  const double s=hands[0].holds==t?-1:1;return {{s*.24,1.02*is.k,.30},{}};}
 void begin_carry(){held_from.clear();held_to.clear();held_time=0;const Pose f=inverse(frame(body));
  for(int h=0;h<2;h++){const Thing t=hands[h].holds;if(t&&t.kind!=control){if(t.kind==part&&attached(t.i))continue;held_from[key(t)]=f*pose(t);held_to[key(t)]=carry(t);}else{held_from[-1-h]=f*hands[h].x;held_to[-1-h]=rest(h);}}}
 static double ease(double u){u=std::clamp(u,0.,1.);return u*u*u*(10-15*u+6*u*u);}
 void carried_on(double dt){held_time+=dt;const double s=ease(held_time/.7);const Pose f=frame(body);
  for(auto& [k,a]:held_from){const Pose b=k<0?at_ease(-1-k):held_to[k];const Pose p=f*Pose{a.x+(b.x-a.x)*s,part_way(a.q,b.q,s)};if(k<0){Pose& x=hands[-1-k].x;const double q=turn_between(x.q,p.q);x={p.x,q>HAND_TURN*dt?part_way(x.q,p.q,HAND_TURN*dt/q):p.q};}else{const Thing t{k/100000,k%100000};put_at(t,p);}}
  hold_on();}
 void hold_on(){for(auto& h:hands)if(h.holds&&!(job.on&&job.tool<0&&&h==&hands[job.hand]))h.x=pose(h.holds)*h.rel;}
 // Walks to a stance, with what the hands carry.
 // To a place to stand or to lie: from the board he first rolls out and gets up, to it he fetches it, sits down on it, lies back and pushes himself under.
 Task walk(Body goal,bool with=false){
  struct Way_ {std::vector<Task> l;std::size_t i=0;bool begun=false;};auto s=std::make_shared<Way_>();
  return [this,goal,with,s](double dt)->int{
   if(!s->begun){s->begun=true;Body g=goal;const bool down=body.lie>.5,lies=g.lie>.5;if(lies){g.lie=1;g.high=BOARD;g.lean=0;}
    if(!down&&!lies)s->l={go_to(g,with)};
    else if(down&&lies&&rolls(body,g,-1)){trail.push_back(g);s->l={roll(g)};}
    else{if(anchored(0)||anchored(1)){kept=anchored(0)?0:1;return fail(far,{});}const auto low=floor_map(.1,false,false);
     if(down){double o=out_from_under(body,low);Body from=body;for(int k=int(trail.size())-1;o<0&&k>=0;k--){from=trail[k];s->l.push_back(roll(from));o=out_from_under(from,low);}if(o<0&&!trail.empty()&&came_in>=0)o=out_from_under(from,low,came_in);if(o<0&&mate){s->l.clear();from=body;o=turns_out(from,low,s->l);}if(o<0)return fail(blocked,{});const Body e=moved(from,o);Body up=e;const V p=foot(e);up.lie=0;up.x=p.x;up.z=p.z;up.high=.62*is.k;up.lean=.30;Body tall=up;tall.high=1.34*is.k;tall.lean=.05;for(Task t:{Task(roll(e)),Task(turn_over(up)),Task(now([this]{board.with=false;return 1;})),Task(go_to(tall,true))})s->l.push_back(t);}
     if(lies){const double o=out_from_under(g,low);if(o<0)return fail(blocked,{});trail={g};came_in=o;const Body e=moved(g,o);const V p=foot(e),m=chest(e)+ahead(e)*.25;Body at=e;at.lie=0;at.x=p.x;at.z=p.z;at.high=1.34*is.k;at.lean=.05;Body sit=at;sit.high=.62*is.k;sit.lean=.30;
      if(std::hypot(board.x-m.x,board.z-m.z)>.3){Body b=at;const auto map=floor_map();bool ok=false;for(double e_:{DRAWN,-DRAWN}){b.x=board.x+std::sin(board.yaw)*e_;b.z=board.z+std::cos(board.yaw)*e_;b.yaw=e_>0?board.yaw:board.yaw+pi;if(map[cell(b.x,b.z)]!=2){ok=true;break;}}if(ok)s->l.push_back(go_to(b,true));Body low_=b;low_.high=is.k;low_.lean=.35;s->l.push_back(slide(low_));s->l.push_back(now([this]{board.with=true;return 1;}));}
      s->l.push_back(go_to(at,true));s->l.push_back(now([this]{board.with=false;return 1;}));s->l.push_back(slide(sit));s->l.push_back(turn_over(e));s->l.push_back(roll(g));}
     else s->l.push_back(go_to(g,with));}}
   while(s->i<s->l.size()){const int r=s->l[s->i](dt);if(r!=1)return r;s->i++;return s->i>=s->l.size();}
   return 1;};}
 // Where he came in something stands by now, the goods of the van perhaps: he turns on the board, shifts a little and looks for another way out.
 double turns_out(Body& from,const std::vector<unsigned char>& low,std::vector<Task>& l)const{
  for(int k=1;k<=7;k++)for(double side:{.2,-.2})for(V d:{V{0,0,0},V{.3,0,0},V{-.3,0,0},V{0,0,.3},V{0,0,-.3}}){std::vector<Body> way;Body a=from;bool ok=true;
   for(int n=1;n<=k&&ok;n++){Body b=from;b.yaw=from.yaw+side*n;b.x+=d.x*n/k;b.z+=d.z*n/k;ok=rolls(a,b,-1);way.push_back(a=b);}
   if(!ok)continue;const double o=out_from_under(a,low);if(o<0)continue;for(const Body& b:way)l.push_back(const_cast<Work*>(this)->roll(b));from=a;return o;}
  return -1;}
 // Between sitting on the board and lying on it; the feet stay where they are.
 Task turn_over(Body to){struct S {Body a;double t=-1;};auto s=std::make_shared<S>();return [this,to,s](double dt)->int{if(s->t<0){s->t=0;s->a=body;begin_carry();}s->t+=dt;const double u=ease(s->t/3.);const Body& a=s->a;
   body.x=a.x+(to.x-a.x)*u;body.z=a.z+(to.z-a.z)*u;body.yaw=a.yaw+std::remainder(to.yaw-a.yaw,2*pi)*u;body.high=a.high+(to.high-a.high)*u;body.lean=a.lean+(to.lean-a.lean)*u;body.lie=a.lie+(to.lie-a.lie)*u;carried_on(dt);if(u<1)return 0;body.lie=to.lie;return 1;};}
 Task roll(Body to){auto s=std::make_shared<bool>(false);return [this,to,s](double dt)->int{if(!*s){*s=true;begin_carry();}const double x=to.x-body.x,z=to.z-body.z,d=std::hypot(x,z),y=std::remainder(to.yaw-body.yaw,2*pi);
   if(d>1e-6){const double k=std::min(1.,.35*dt/d);body.x+=x*k;body.z+=z*k;}body.yaw+=std::clamp(y,-.8*dt,.8*dt);carried_on(dt);
   if((anchored(0)||anchored(1))&&held_time>8){kept=anchored(0)?0:1;return fail(far,{});}return d<1e-3&&std::abs(y)<1e-3&&held_time>.7;};}
 Task go_to(Body goal,bool with=false){
  struct State {std::vector<V> path;std::size_t i=0;bool begun=false,moves=false;double there=0;};auto s=std::make_shared<State>();
  return [this,goal,s,with](double dt)->int{
   if(!s->begun){s->begun=true;const double far=std::hypot(goal.x-body.x,goal.z-body.z);s->moves=with||far>.03;
    if(far>.25){auto map=floor_map();if(mate)for(int i=-3;i<=3;i++)for(int j=-3;j<=3;j++)if(i*i+j*j<10&&std::hypot(mate->body.x+.1*i-goal.x,mate->body.z+.1*j-goal.z)>.15&&std::hypot(mate->body.x+.1*i-body.x,mate->body.z+.1*j-body.z)>.15)map[cell(mate->body.x+.1*i,mate->body.z+.1*j)]=2;      // round the other one
const bool tight_=map[cell(body.x,body.z)]==2;int c=cell(body.x,body.z);std::vector<double> d;
     for(int r:{5,10,15}){if(tight_)for(int i=-r;i<=r;i++)for(int j=-r;j<=r;j++){auto& m=map[cell(body.x+.1*i,body.z+.1*j)];if(m==2)m=1;}      // out of a tight place, as he came in
      d=distances(map,cell(goal.x,goal.z));if(!tight_||d[c]<1e8)break;}
     if(d[c]>1e8)return fail(blocked,{});
     for(int n=0;n<2000&&d[c]>.02;n++){int b=c;for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){const int u=c/121+i,v=c%121+j;if(u>=0&&v>=0&&u<=150&&v<=120&&d[u*121+v]<d[b])b=u*121+v;}if(b==c)break;c=b;s->path.push_back(place(c));}
     // Cut the corners that a person cuts.
     std::vector<V> cut;V at{body.x,0,body.z};for(std::size_t i=0;i<s->path.size();){std::size_t k=i;for(std::size_t j=s->path.size()-1;j>i;j--){const V e=s->path[j]-at;const int n=int(norm(e)*20)+1;bool ok=true;for(int q=1;q<n&&ok;q++){const V p=at+e*(double(q)/n);ok=map[cell(p.x,p.z)]==0;}if(ok){k=j;break;}}at=s->path[k];cut.push_back(at);i=k+1;}
     s->path=cut;}
    if(!s->path.empty())s->path.pop_back();
    s->path.push_back({goal.x,0,goal.z});if(s->moves)begin_carry();}
   V e=s->path[s->i]-V{body.x,0,body.z};double l=norm(e);const bool last=s->i+1==s->path.size();
   while(l<.12&&!last&&s->i+1<s->path.size()){s->i++;e=s->path[s->i]-V{body.x,0,body.z};l=norm(e);if(s->i+1==s->path.size())break;}
   double load=0;for(const auto& h:hands)if(h.holds&&(h.holds.kind==part))load+=mass(h.holds)*.5;
   const double left=std::hypot(goal.x-body.x,goal.z-body.z),speed=(left<.35?.6:1.3)/(1+load/25),go=std::min(l,speed*dt);
   if(l>1e-9){body.x+=e.x/l*go;body.z+=e.z/l*go;body.step+=go;}
   const bool ahead_=left>.8;const double want=ahead_&&l>1e-6?std::atan2(e.x,e.z):goal.yaw;double turn_=std::remainder(want-body.yaw,2*pi);body.yaw+=std::clamp(turn_,-3.2*dt,3.2*dt);
   auto to=[&](double& x,double y,double v){x+=std::clamp(y-x,-v*dt,v*dt);};
   body.high=knees(left>1.?std::max(1.34*is.k,goal.high):goal.high,.75,dt);to(body.lean,left>.6?.05:goal.lean,.7);
   if(s->moves)carried_on(dt);if((left<1e-3||anchored(0)||anchored(1))&&(s->there+=dt)>(left<1e-3?2.5:6.)){if(left<.05)return 1;kept=anchored(0)?0:anchored(1)?1:-1;return fail(far,{});}      // a hand that holds on lets the body go only so far
   body.yaw=std::remainder(body.yaw,2*pi);
   return left<1e-3&&std::abs(std::remainder(goal.yaw-body.yaw,2*pi))<1e-3&&std::abs(goal.high-body.high)<1e-3&&std::abs(goal.lean-body.lean)<1e-3&&(!s->moves||held_time>.7);
  };}

 // ---------- hands ----------
 // It lies on the floor with the car over it: only a raised car gives the hand a way.
 bool beneath(Thing t)const{if(t.kind==part?parts[t.i].where!=lying:t.kind!=screw||screws[t.i].where!=DROPPED)return false;const V p=t.kind==part?pose(t).at(whole(t.i).middle):pose(t).x;
  const int c=cell(p.x,p.z);return p.y<.35&&lift<1.&&floor_map(0,true)[c]>floor_map(0,false)[c];}
 int fail(int n,Thing w,double v=0){if(n==far&&beneath(w))n=low;note=n;who=w;value=n==far?1+kept:v;todo.clear();soon.clear();lead={};flat_=false;stopped=true;return -1;}
 void say(int n,Thing w={},double v=0){note=n;who=w;value=v;}
 static V hand_point(int h,V p){return {h?-p.x:p.x,p.y,p.z};}
 // Metal in the way of a closed hand and its forearm.
 double hand_hit(const Pose& x,int h,int skip)const{
  static const struct{V p;double r;} at[]={{{0,-WRIST,0},.030},{{0,-WRIST-.09,0},.040},{{.036,.035,-.004},.014},{{-.036,.035,-.004},.014},{{.036,-.035,-.004},.014},{{-.036,-.035,-.004},.014},{{.02,.075,.022},.012},{{-.025,.070,.022},.012}};
  double s=0;for(const auto& a:at){const V p=x.at(hand_point(h,a.p));s+=std::max(0.,a.r-metal(p,a.r,skip))+std::max(0.,a.r-walls(p,a.r));}return s;}
 // The part that the hand or its forearm meets first.
 Thing hand_meets(const Pose& x,int h)const{double least=1e9;int by=-1;for(const V p:{V{0,0,0},V{0,-WRIST,0},V{0,-WRIST-.09,0},V{.036,0,0},V{-.036,0,0},V{0,.075,.022}}){int who_=-1;const double g=metal(x.at(hand_point(h,p)),.06,-1,-1,&who_);if(who_>=0&&g<least){least=g;by=who_;}}return by<0?Thing{}:Thing{part,by};}
 // Two bones from the wrist to the shoulder: the elbow hangs down and a little to the outside. The same law is in race/shop/arms.js.
 V elbow(V w,V s,int h,double swing_=0)const{V d=s-w;const double far_=std::min(norm(d),is.upper+is.fore-.002);d=unit(d);V o=cross(V{0,1,0},d)*(h?-1.:1.);if(norm(o)>1e-3)o=unit(o);V side=V{0,-1,0}+o*.35;side=unit(side-d*dot(side,d));if(swing_!=0)side=side*std::cos(swing_)+cross(d,side)*((h?-1.:1.)*std::sin(swing_));      // swing: outward and up
  const double x=(far_*far_+is.fore*is.fore-is.upper*is.upper)/(2*far_);return w+d*x+side*std::sqrt(std::max(0.,is.fore*is.fore-x*x));}
 // What a wrist does not like: it bends well up and down, but little to the sides; a palm that looks up is less strong.
 double wrist_bend(const Pose& x,int h,V from)const{const V w=wrist(x),d=transpose(basis(x.q))*unit(w-elbow(w,from,h));const double a=std::atan2(d.z,d.y)/.9,b=std::asin(std::clamp(d.x,-1.,1.))/.4;return a*a+b*b+8*(std::max(0.,std::abs(a)-1.4)+std::max(0.,std::abs(b)-1.4))+.2*std::max(0.,x.turn({0,0,1}).y);}
 // The same for the arm as it is now, with its elbow where it is; below 1 nobody notices it.
 double strained(const Pose& x,int h,double swing_)const{const V w=wrist(x),d=transpose(basis(x.q))*unit(w-elbow(w,shoulder(body,h),h,swing_));const double a=std::atan2(d.z,d.y)/.9,b=std::asin(std::clamp(d.x,-1.,1.))/.4;return a*a+b*b;}
 V wrist(const Pose& x)const{return x.at({0,-WRIST,0});}
 // The best hand round a bar with centre c and axis a.
 // front, top: for a pistol grip, where its trigger looks and where its barrel is: the index finger comes to lie at the trigger, the forearm behind the grip.
 Pose on_bar(int h,V c,V a,double r,V from,int skip,double* cost=nullptr,V front={},V top_={})const{
  a=unit(a);const V u=across(a),v=cross(a,u);Pose best;double least=1e9;
  for(int k=0;k<24;k++){const double f=k*pi/12;const V y=u*std::cos(f)+v*std::sin(f);
   for(double s:{1.,-1.})for(double aslant:{0.,-.18,.18,-.36,.36}){const V z=cross(a*s,y),x=a*s*std::cos(aslant)+cross(z,a*s)*std::sin(aslant);Pose p;p.q=quaternion({x,cross(z,x),z});p.x=c-basis(p.q)*bar_spot(r);      // a bar lies a little aslant in a real hand
    double w=wrist_bend(p,h,from)+aslant*aslant+3*std::max(0.,norm(wrist(p)-from)-is.reach+.03)+.05*std::max(0.,-dot(x*(h?-1:1),V{0,1,0}))+(norm(front)>.5?4*(1-dot(unit(y*.85+z*.5),front))+6*(1-dot(x*(h?-1:1),top_)):0);if(w>=least)continue;w+=30*hand_hit(p,h,skip);
    if(w<least){least=w;best=p;}}}
  if(cost)*cost=least;return best;}
 // The hand on the handle of a tool that is at `at`; nearer: so far from its middle towards the head.
 Pose on_handle(int h,const Tool& k,const Pose& at,double nearer=0)const{return on_bar(h,at.at({0,k.neck+k.ext,k.axial?0:k.lever-nearer}),at.turn(k.axial?V{0,1,0}:V{0,0,1}),k.bar,shoulder(body,h),-1,nullptr,k.impact?at.turn({0,-1,0}):V{},k.impact?at.turn({0,0,-1}):V{});}
 // Thumb and two fingers at c; `into` is where the fingers may point.
 Pose on_tip(int h,V c,V into,V from,int skip,double* cost=nullptr,double freely=1.2,double r=.0105,const std::vector<Q>* other=nullptr)const{
  into=unit(into);const V spot=hand_point(h,pinch_spot(r)),f=unit(V{0,.55,.84});const V u=across(into),v=cross(into,u);Pose best;double least=1e9;
  for(double tilt=0;tilt<=freely;tilt+=.4)for(int k=0;k<(tilt>0?8:1);k++){const V d=into*std::cos(tilt)+(u*std::cos(k*pi/4)+v*std::sin(k*pi/4))*std::sin(tilt);
   const V p1=across(d),p2=cross(d,p1);for(int j=0;j<12;j++){const V x=p1*std::cos(j*pi/6)+p2*std::sin(j*pi/6);
    // Hand frame with f along d and its x along x.
    const V g=cross(x,d);const M world{x,g,d};const M local{V{1,0,0},cross(f,V{1,0,0}),f};Pose p;p.q=quaternion(world*transpose(local));p.x=c-basis(p.q)*spot;
    if(other&&std::any_of(other->begin(),other->end(),[&](Q q){return turn_between(q,p.q)<.6;}))continue;
    double w=wrist_bend(p,h,from)+.25*tilt+3*std::max(0.,norm(wrist(p)-from)-is.reach+.03)+.9*std::max(0.,dot(unit(p.x-c),unit(eye(body)-c))-.55);if(w>=least)continue;      // the hand stays out of its own sight
   if(skip>=0)for(V q:{V{0,0,0},V{.03,.03,0},V{-.03,.03,0},V{0,-.03,0}})w+=30*std::max(0.,PALM-gap_whole(whole(skip),pose_of(skip).back(p.at(q)),.05));w+=30*hand_hit(p,h,skip);if(w<least){least=w;best=p;}}}
  if(cost)*cost=least;return best;}
 // The palm goes along z until it lies on the thing; then how much the stretched fingers would be in it. Beyond 1: it never touched.
 double lay_on(const Whole& p,const Pose& o,V& at,V x,V y,V z,double most)const{
  // Beyond the least so far and a little nothing is asked; from afar a panel may answer short of the truth (see Cloud), so there it is more.
  auto near=[&]{double d=9;for(double b:{-.03,0.,.03})for(double a:{-.028,0.,.028})d=std::min(d,gap_whole(p,o.back(at+y*b+x*a),d<.018?d+.008:d+.15));return d-PALM;};
  double d=1,gone=0;for(int j=0;j<120&&gone<most;j++){d=near();if(d<.001)break;const double s=std::max(.6*d,.0008);at+=z*s;gone+=s;}
  if(d>=.001)return 9;for(int j=0;j<30&&d<-.0008;j++){at+=z*std::max(-.004,d);d=near();}
  double in=0;for(double b:{.07,.10,.13})for(double a:{-.034,0.,.034})in+=(2/3.)*std::max(0.,.009-gap_whole(p,o.back(at+y*b+x*a+z*.004)));return in;}
 // A palm against the outside of a part, pressed in direction `in`.
 // How deep the closed fingers would be in the part, beyond what soft pads give way.
 double finger_depth(const Pose& x,int h,int i)const{const Grip g=fingers_on(x,h,{part,i},THUMB_NOT);const Pose o=pose_of(i);double deep=0;for(int k=1;k<5;k++){V p[4];bones(k,g.bend[k],g.across,g.spread,p);for(int j=0;j<3;j++)for(double u:{.35,.7,1.})deep=std::max(deep,fingers()[k].r-.004-gap_whole(whole(i),o.back(x.at(hand_point(h,p[j]+(p[j+1]-p[j])*u))),.02));}return deep;}
 bool on_side(int h,int i,V in_,V from,Pose& best,double& least,V beside_={},double most=1e9)const{      // most: what costs more is of no use
  const Whole& p=whole(i);const Pose o=pose_of(i);const V c=o.at(p.middle)+beside_;in_=unit(in_);const V u=across(in_),v=cross(in_,u);least=1e9;std::vector<std::pair<double,Pose>> l;
  struct Laid {V at;double in=9;};std::vector<Laid> laid(48);int n=0;{std::atomic<int> next{0};const double offs[4]={0.,-.06,.06,-.14};
   const auto some=[&]{for(int j;(j=next++)<48;){const int k=j%12;const V y=u*std::cos(k*pi/6)+v*std::sin(k*pi/6);V at=c-in_*(p.far+.05)+V{0,offs[j/12],0};laid[j].in=lay_on(p,o,at,cross(y,in_),y,in_,2*p.far+.05);laid[j].at=at;}};crew(48,some);}
  for(double off:{0.,-.06,.06,-.14})for(int k=0;k<12;k++){const V y=u*std::cos(k*pi/6)+v*std::sin(k*pi/6),x=cross(y,in_);V at=laid[n].at;const double in=laid[n++].in;
   if(in>1)continue;Pose q{at,quaternion({x,y,in_})};double w=30*in+wrist_bend(q,h,from)+30*hand_hit(q,h,i)+std::abs(off)*2+1.5*std::max(0.,dot(at-c,in_)+.02)+std::max(0.,norm(wrist(q)-from)-is.reach+.05);if(w<most)l.push_back({w,q});}
  // How the fingers would lie takes long to find: only for the best, until no other can be better.
  std::stable_sort(l.begin(),l.end(),[](const auto& a,const auto& b){return a.first<b.first;});
  for(const auto& [w,q]:l){if(w>=least)break;const double all=w+250*finger_depth(q,h,i);if(all<least){least=all;best=q;}}
  return least<1e8;}
 // A wheel or a disc: broad and thin. It is carried upright, its flat side to the body, a hand on each side of the rim.
 int thin(int i)const{const Whole& p=whole(i);const V e=p.hi-p.lo;const double l[3]={e.x,e.y,e.z};const int k=l[0]<=l[1]&&l[0]<=l[2]?0:l[1]<=l[2]?1:2;const double a=std::min(l[(k+1)%3],l[(k+2)%3]),b=std::max(l[(k+1)%3],l[(k+2)%3]);return l[k]<.7*a&&a>.7*b&&p.far>.12&&p.far<.45?k:-1;}
 // Where the wrists come to be when both hands hold it at `at`, seen from `out`, the side on which the mechanic is.
 // nearer: how far from its middle towards him, for a thing so wide that nobody reaches over half of it. The wrists carry the moment of that.
 double edge(int i,const Pose& at,V out)const{const Whole& p=whole(i);const V e=p.hi-p.lo,q=inverse(at).turn(out);return std::min(i==shared?9.:is.wrists/(9.81*std::max(.1,p.mass)),std::max(0.,.5*(std::abs(q.x)*e.x+std::abs(q.y)*e.y+std::abs(q.z)*e.z)-.08));}
 // Something round and heavy that stands on its edge is lifted from below, a hand on each side of its lowest point: how far below its middle, as a share of the way out. One that lies is taken at its sides.
 double from_below(int i,const Pose& at)const{const int k=thin(i);return k>=0&&std::abs(at.turn(k==0?V{1,0,0}:k==1?V{0,1,0}:V{0,0,1}).y)<.5?.5:0;}
 // To the right of it as the hands take it: in the plane of a thing that stands on its edge, however aslant he stands before it.
 V along_it(int i,const Pose& at,V r)const{if(from_below(i,at)<=0)return r;const int k=thin(i);V a=at.turn(k==0?V{1,0,0}:k==1?V{0,1,0}:V{0,0,1});a.y=0;V q=cross(V{0,1,0},a);if(norm(q)<.5)return r;q=unit(q);const double c=dot(q,r);return std::abs(c)<.3?r:q*(c>0?1.:-1.);}
 std::vector<Reach> beside_it(int i,const Pose& at,V out,double nearer=0)const{const Whole& p=whole(i);out.y=0;out=unit(norm(out)>1e-6?out:V{0,0,1});const V r=along_it(i,at,cross(V{0,1,0},out)),c=at.at(p.middle)+out*nearer;const double w=std::min(.36,.72*p.far+.07);const double low=from_below(i,at),n=std::sqrt(1-low*low);const V d{0,-low*w,0};return {{c+r*(w*n)+d+out*.05,0},{c-r*(w*n)+d+out*.05,1}};}
 // What will be before the face: eyes and chest keep off it.
 std::vector<std::pair<int,Pose>> bulk;
 std::vector<std::pair<V,double>> balls;                   // the room that a thing needs that will be turned there
 double crowded(const Body& b)const{double v=0;const V e=eye(b),c=chest(b);for(const auto& [m,r]:balls)v+=4*std::max(0.,r+.16-norm(e-m))+8*std::max(0.,r+.10-norm(c-m));for(const auto& [i,at]:bulk){const Whole& w=whole(i);{const double g=gap_whole(w,at.back(e),.5);v+=6*std::max(0.,.34-g)+25*std::max(0.,.20-g);}for(double d:{0.,-.2,-.4})v+=20*std::max(0.,.15-gap_whole(w,at.back(c+V{0,d,0}),.3));}return v;}
 bool needs_two(int i)const{const Whole& p=whole(i);return p.mass>6||p.far>.24;}
 // One hand on a part: round its longest side where it is thin enough, else with fingertips, else flat on a side.
 bool on_part(int h,int i,V from,Pose& best)const{
  const Whole& p=whole(i);const Pose o=pose_of(i);const V size=p.hi-p.lo,c=o.at(p.middle);const double l[3]={size.x,size.y,size.z};const V a[3]={{1,0,0},{0,1,0},{0,0,1}};double least=1e9;
  const V clear=unit(from-c);
  if(p.far<.055||p.mass<.12){double w;const int k=l[0]>=l[1]&&l[0]>=l[2]?0:l[1]>=l[2]?1:2;V e=o.turn(a[k]);if(dot(e,clear)<0)e=-e;best=on_tip(h,c+e*(.32*l[k]),-e,from,i,&w,1.2,std::clamp(.5*std::min(l[(k+1)%3],l[(k+2)%3]),.004,.030));return true;}
  for(int k=0;k<3;k++){const double m=l[(k+1)%3],n=l[(k+2)%3];if(std::min(m,n)>.095||l[k]<.05)continue;
   for(double t:{0.,-.3,.3})for(int e=0;e<24;e++)for(double s:{1.,-1.}){
    const V ax=o.turn(a[k]),u=across(ax),v=cross(ax,u),y=u*std::cos(e*pi/12)+v*std::sin(e*pi/12),x=ax*s,z=cross(x,y);const V to=c+ax*(t*l[k]);
    V at=to-y*.032-z*(p.far+.03);const double in=lay_on(p,o,at,x,y,z,p.far+.05);
    if(in>1)continue;const Pose q{at,quaternion({x,y,z})};
    const double thick=std::abs(dot(o.turn(a[(k+1)%3]),y))*m+std::abs(dot(o.turn(a[(k+2)%3]),y))*n;
    const double w=90*in+wrist_bend(q,h,from)+30*hand_hit(q,h,i)+8*std::max(0.,thick-.08)+.5*std::abs(t)+.6*std::max(0.,norm(wrist(q)-from)-is.reach+.05);if(w<least){least=w;best=q;}}}
  Pose q;double w;for(V in_:{V{0,1,0},-clear,o.turn(a[0]),-o.turn(a[0]),o.turn(a[1]),-o.turn(a[1]),o.turn(a[2]),-o.turn(a[2])})if(on_side(h,i,in_,from,q,w,{},least-1)&&w+1.<least){least=w+1.;best=q;}
  return least<1e8;}
 // How far a point in the room is from the thing itself.
 double off_thing(Thing t,const Pose& o,V p)const{return t.kind==control||!t?norm(p-panel)-.02:off_it(t,o.back(p));}
 // The same for a point in its own frame. What is `within` or more may come out as anything that is no less.
 double off_it(Thing t,V q,double within=9)const{
   if(t.kind==part)return gap_whole(whole(t.i),q,within);
   if(t.kind==tool){const Tool& k=tools[t.i];const double d=k.s.gap({q.x,q.y-k.ext,q.z},within);return k.ext>0?std::min(d,norm(q-V{0,std::clamp(q.y,0.,k.ext),0})-.011):d;}      // the head stands out by the extension
   const Screw& s=screws[t.i];const double hh=head_high(s);return std::min(joined(std::hypot(q.x,q.z)-head_wide(s),std::abs(q.y-.5*hh)-.5*hh,-1),s.head==NUT?9.:joined(std::hypot(q.x,q.z)-.5e-3*s.diameter,std::abs(q.y+.5e-3*s.length)-.5e-3*s.length,-1));}
 // Where the hand touches what it holds: the gap of the palm, of the five fingers, and how deep the deepest bone is in it (m).
 void touches(int h,double o[7])const{const Thing t=hands[h].holds;for(int k=0;k<7;k++)o[k]=9;if(!t||(job.on&&job.tool<0&&job.hand==h&&job.lifted>0))return;const Pose at=pose(t);const Pose& x=hands[h].x;auto gap=[&](V q){return off_thing(t,at,x.at(hand_point(h,q)));};
  double deep=0;for(double a:{-.03,-.01,.01,.03})for(double b:{-.03,0.,.03})o[0]=std::min(o[0],gap({a,b,0})-PALM);deep=std::min(deep,o[0]);
  for(int k=0;k<5;k++){V p[4];bones(k,hands[h].grip.bend[k],hands[h].grip.across,hands[h].grip.spread,p);for(int j=0;j<3;j++)for(double u:{.35,.7,1.}){const double g=gap(p[j]+(p[j+1]-p[j])*u)-fingers()[k].r;o[k+1]=std::min(o[k+1],g);}deep=std::min(deep,o[k+1]);}
  o[6]=-deep;}
 Grip fingers_on(const Pose& x,int h,Thing t,double thumb=THUMB_SEARCHES,const Pose* there=nullptr)const{      // there: as if the thing were at this place
  // Only what is near counts; the thing itself and the metal beside it.
  const Pose o=there?*there:pose(t);const int skip=t.kind==part?t.i:-1;std::vector<int> close;refresh();
  const Whole* w=skip>=0?&whole(skip):nullptr;for(int i=0;i<int(parts.size());i++)if(!(w&&w->has(i))&&(parts[i].where==fitted||(focus>=0&&base(i)==focus))&&parts[i].s.known()&&norm(seen[i].mid-x.at({0,.06,.03}))<parts[i].s.far+.13)close.push_back(i);
  const M hand=basis(x.q),turned_=transpose(basis(o.q));const bool fixed=t.kind!=part&&t.kind!=tool&&t.kind!=screw;
  // Beyond `need` and a little (the box of a part is drawn round points on it, which lie up to 2 mm within a round thing) nothing is asked.
  auto own=[&](V p,double need=9){return fixed?norm(p-panel)-.02:off_it(t,turned_*(p-o.x),need<9?need+.008:9);};
  auto felt=[&](V q,double need=9){const V p=x.x+hand*hand_point(h,q);double d=own(p,need);for(int i:close)if(d>0){const Shape& k=parts[i].s;const V m=seen[i].T*(p-seen[i].x);if(norm(m-k.middle)<k.far+.02)d=std::min(d,k.gap(m,.02)+.004);}return d;};
  auto self=[&](V q){return own(x.x+hand*hand_point(h,q));};
  // Small things between the pads of thumb and two fingers, a broad side under the flat hand, everything else in the fist.
  auto pads=[&](V m,int only,double spread){return pinch(self,felt,{h?-m.x:m.x,m.y,m.z},only,spread,Together{this});};
  if(t.kind==screw)return pads(x.back(o.at({0,.5*head_high(screws[t.i]),0})),0b110,0);
  if(t.kind==control)return pads(x.back(panel),0b110,0);
  if(t.kind==part){if(w->far<.055||w->mass<.12){const V e=w->hi-w->lo;double l[3]={e.x,e.y,e.z};std::sort(l,l+3);return pinch(self,felt,pinch_spot(std::clamp(.5*l[0],.004,.030)),0b1110,.2,Together{this});}
   if(own(x.at({0,.085,0}))<.026&&own(x.at({0,-.03,0}))<PALM+.02)return close_round(felt,1,true,thumb);}
  return close_round(felt,1,false,thumb);}
 // Three fingers and the thumb round the head of a tool.
 Grip fingers_round(const Pose& x,int h,Thing t,V c)const{const Pose o=pose(t);const V m=x.back(c);const M hand=basis(x.q),turned_=transpose(basis(o.q));auto f=[&](V q,double need=9){return off_it(t,turned_*(x.x+hand*hand_point(h,q)-o.x),need<9?need+.008:9);};return pinch(f,f,{h?-m.x:m.x,m.y,m.z},0b1110,.4);}
 static Grip open_hand(){Grip g;for(int k=0;k<5;k++)for(int j=0;j<3;j++)g.bend[k][j]=k?.12+.10*j:.05;return g;}
 static Grip soft_hand(){Grip g;for(int k=0;k<5;k++)for(int j=0;j<3;j++)g.bend[k][j]=k?.45+.12*j:.25;return g;}
 static double span(const Pose& a,const Pose& b,double load){const double d=norm(b.x-a.x),q=turn_between(a.q,b.q);return std::max({.12,1.875*d/1.15,1.875*q/6.5,std::sqrt(5.8*d/9)})*(1+load/12);}
 // What the shoulders have to go so that these wrists come within the arm: the body leans and steps with the hand.
 struct Follow {V g{};double done=0;};
 Follow short_of(std::initializer_list<std::pair<int,V>> l)const{Follow f;for(auto [h,w]:l){const V e=w-shoulder(body,h);const double n=norm(e);if(n>is.reach-.008){const V g=e*((n-is.reach+.008)/n);if(norm(g)>norm(f.g))f.g=g;}}if(norm(f.g)>.25)f.g=f.g*(.25/norm(f.g));return f;}
 void go_along(Follow& f,double u){const double d=u-f.done;f.done=u;shift(f.g*d);}
 // The way of a hand from one pose to another: it turns at the end of its forearm, wherever that points meanwhile, so between two poses that a wrist can do there is none that it cannot.
 Q forearm(const Pose& x,int h)const{const V w=wrist(x),s=shoulder(body,h),e=elbow(w,s,h,swing[h]),y=unit(w-e),n=cross(y,s-e);return norm(n)<1e-6?frame_yz(y,across(y)):frame_yz(y,unit(n));}
 Pose along(int h,const Pose& a,const Pose& b,double u)const{const Q p=normalized(inverse(Pose{{},forearm(a,h)}).q*a.q),q=normalized(inverse(Pose{{},forearm(b,h)}).q*b.q),t=part_way(p,q,u);
  Pose x{a.x+(b.x-a.x)*u,part_way(a.q,b.q,u)};if(u>0&&u<1)for(int k=0;k<3;k++)x.q=normalized(forearm(x,h)*t);else x.q=u>0?b.q:a.q;return x;}
 // An empty hand goes from where it is to a pose that is worked out when it starts.
 Task reach(int h,std::function<Pose()> to){struct S {Pose a,b;double t=0,T=0;Follow f;};auto s=std::make_shared<S>();
  return [this,h,to,s](double dt)->int{if(s->T==0){s->a=hands[h].x;s->b=to();s->T=span(s->a,s->b,0);s->f=short_of({{h,wrist(s->b)}});}s->t+=dt;const double u=ease(s->t/s->T);go_along(s->f,u);hands[h].x=along(h,s->a,s->b,u);return s->t>=s->T;};}
 // A thing in the hands goes to a pose.
 Follow held_short(Thing t,const Pose& b)const{const bool r=hands[0].holds==t,l=hands[1].holds==t;const V a=wrist(b*hands[0].rel),c=wrist(b*hands[1].rel);return r&&l?short_of({{0,a},{1,c}}):r?short_of({{0,a}}):l?short_of({{1,c}}):Follow{};}
 Task bring(Thing t,std::function<Pose()> to,double slow=1){struct S {Pose a,b;double t=0,T=0;Follow f;};auto s=std::make_shared<S>();
  return [this,t,to,s,slow](double dt)->int{if(s->T==0){s->a=pose(t);s->b=to();s->T=span(s->a,s->b,mass(t))*slow;s->f=held_short(t,s->b);}s->t+=dt;const double u=ease(s->t/s->T);go_along(s->f,u);
   const int h=hands[0].holds==t?0:1;const Pose rel=hands[h].rel;if(hands[h].holds==t&&!(hands[1-h].holds==t))put_at(t,along(h,s->a*rel,s->b*rel,u)*inverse(rel));      // in one hand it goes the way of the hand
   else put_at(t,{s->a.x+(s->b.x-s->a.x)*u,part_way(s->a.q,s->b.q,u)});hold_on();return s->t>=s->T;};}
 // What one hand holds goes to a pose where the hand has to hold it another way: it takes the new hold on the way there.
 Task bring_so(int h,Thing t,Pose at,Pose rel){struct S {Pose a,r;double t=0,T=0;Follow f;};auto s=std::make_shared<S>();
  return [this,h,t,at,rel,s](double dt)->int{if(!(hands[h].holds==t)||hands[1-h].holds==t){if(s->T==0){s->T=1;soon={shift(h,t,rel),bring(t,[at]{return at;})};}return 1;}
   if(s->T==0){s->a=hands[h].x;s->r=hands[h].rel;s->T=std::max(span(s->a,at*rel,mass(t)),1.875*turn_between(s->r.q,rel.q)/6.5);s->f=short_of({{h,wrist(at*rel)}});}
   s->t+=dt;const double u=ease(s->t/s->T);go_along(s->f,u);const Pose now_{s->r.x+(rel.x-s->r.x)*u,part_way(s->r.q,rel.q,u)};hands[h].rel=now_;put_at(t,along(h,s->a,at*rel,u)*inverse(now_));hold_on();
   if(s->t<s->T)return 0;hands[h].grip=hold_again(h,t);return 1;};}
 // To a pose where the wrist would not like the old hold: what one hand holds and what is light turns in the fingers on the way, a handle always.
 Task bring_well(Thing t,std::function<Pose()> to,double slow=1){return [this,t,to,slow](double)->int{
   const int h=hands[0].holds==t?0:1;const Pose at=to();soon={bring_round(t,[at]{return at;},slow)};if(!(hands[h].holds==t)||hands[1-h].holds==t||(t.kind==part&&(whole(t.i).mass>2||whole(t.i).far>.15)))return 1;      // what is long or heavy does not turn in the fingers
   const double now_=strained(at*hands[h].rel,h,swing[h]);if(now_<1.5)return 1;Pose x;const V from=shoulder(body,h);
   if(t.kind==tool){const Tool& k=tools[t.i];x=on_handle(h,k,at);}
   else if(t.kind==part){const Pose was=parts[t.i].at;parts[t.i].at=at;const bool ok=on_part(h,t.i,from,x);parts[t.i].at=was;if(!ok)return 1;}else return 1;
   if(strained(x,h,swing[h])<now_-.5)soon={bring_so(h,t,at,inverse(at)*x)};return 1;};}
 // The palm stays where it is and turns a little, if the closed fingers would otherwise be in the thing.
 Pose room_for_fingers(const Pose& x,int h,int i)const{double least=finger_depth(x,h,i);if(least<.004)return x;Pose best=x;for(double u:{.15,-.15,.3,-.3,.45,-.45}){const Pose p{x.x,normalized(rotation(x.turn({0,0,1}),u)*x.q)};if(hand_hit(p,h,i)>hand_hit(x,h,i)+.002||gap_whole(whole(i),pose(Thing{part,i}).back(p.x),.08)>PALM+.004)continue;const double d=finger_depth(p,h,i)+.004*std::abs(u);if(d<least-.001){least=d;best=p;}}return best;}
 // A thing in both hands turns between them: each hand comes to lie on it as it would take it in its new place, and keeps touching it on the way.
 Task bring_round(Thing t,std::function<Pose()> to,double slow=1){
  struct S {Pose a,b,r0[2],r1[2],way[2][17];Grip g[2][9];int known=0;double t=0,T=0;bool round=false;Follow f;};auto s=std::make_shared<S>();constexpr int N=8;
  auto held=[this,t,s](int h,double u){const V m=whole(t.i).middle,p=s->r0[h].x-m,q=s->r1[h].x-m;const double l=norm(p)+(norm(q)-norm(p))*u;const V d=p+(q-p)*u,n=norm(d)>1e-6?unit(d):unit(p);
   // Along the outside: palm and fingers stay at the surface.
   Pose r{m+n*l,part_way(s->r0[h].q,s->r1[h].q,u)};if(u>.999||u<.001)return r;const Whole& w=whole(t.i);
   for(int k=0;k<14;k++){double d=9;V near{};auto at=[&](V q,double off){const V p_=r.at(q);const double g=gap_whole(w,p_,.12)-off;if(g<d){d=g;near=p_;}};
    for(double b:{-.03,0.,.03})for(double a:{-.028,0.,.028})at({a,b,0},PALM);for(double b:{.07,.10,.13})for(double a:{-.034,0.,.034})at({a,b,.004},.007);
    if(std::abs(d)<.0015)break;constexpr double e=.003;const double g0=gap_whole(w,near,.12);V up{gap_whole(w,near+V{e,0,0},.12)-g0,gap_whole(w,near+V{0,e,0},.12)-g0,gap_whole(w,near+V{0,0,e},.12)-g0};      // away from the surface where it is nearest
    up=d>0&&norm(up)>.2*e?unit(up):n;r.x+=up*std::clamp(-.8*d,-.03,.03);}
   return r;};
  auto way=[s](double u)->Pose{return {s->a.x+(s->b.x-s->a.x)*u,part_way(s->a.q,s->b.q,u)};};
  return [this,t,to,s,slow,held,way](double dt)->int{
   if(s->T==0){s->a=pose(t);s->b=to();s->T=span(s->a,s->b,mass(t))*slow;s->round=t.kind==part&&hands[0].holds==t&&hands[1].holds==t&&turn_between(s->a.q,s->b.q)>.3;
    if(s->round){parts[t.i].at=s->b;for(int h=0;h<2;h++)s->r0[h]=s->r1[h]=hands[h].rel;
     for(int way_:{0,2,1}){Pose x[2];bool all=true;for(int h=0;h<2;h++)all=all&&grasp(h,t,true,x[h],way_==1)&&norm(wrist(x[h])-shoulder(body,h))<=is.reach+(way_==2?.12:.02);if(!all)continue;for(int h=0;h<2;h++)s->r1[h]=inverse(s->b)*(t.kind==part?room_for_fingers(x[h],h,t.i):x[h]);break;}      // only where both arms get to it, else they keep their hold
     for(int h=0;h<2;h++)for(int k=0;k<=2*N;k++)s->way[h][k]=held(h,double(k)/(2*N));
     for(int h=0;h<2;h++)s->g[h][0]=hands[h].grip;
     parts[t.i].at=s->a;s->T=std::max(s->T,1.1);s->f=short_of({{0,wrist(s->b*s->r1[0])},{1,wrist(s->b*s->r1[1])}});}else s->f=held_short(t,s->b);}
   s->t+=dt;const double u=ease(s->t/s->T);go_along(s->f,u);put_at(t,way(u));
   if(s->round)for(const int k=int(std::min(u,.99999)*N)+1;s->known<k;){const Pose o=way(double(++s->known)/N);std::atomic<int> next{0};const auto some=[&]{for(int h;(h=next++)<2;)s->g[h][s->known]=fingers_on(o*s->way[h][2*s->known],h,t,THUMB_SEARCHES,&o);};crew(2,some);}
   if(s->round)for(int h=0;h<2;h++){const double n=std::min(u,.99999)*N;const int k=int(n),j=int(2*n);closed_on[h]=t;closed_at[h]=hands[h].rel={s->way[h][j].x+(s->way[h][j+1].x-s->way[h][j].x)*(2*n-j),part_way(s->way[h][j].q,s->way[h][j+1].q,2*n-j)};hands[h].grip=mixed(s->g[h][k],s->g[h][k+1],n-k);}
   hold_on();return s->t>=s->T;};}
 Task fingers_to(int h,std::function<Grip()> to,double T){struct S {Grip a,b;double t=0;bool on=false;};auto s=std::make_shared<S>();
  return [this,h,to,T,s](double dt)->int{if(!s->on){s->on=true;s->a=hands[h].grip;s->b=to();}s->t+=dt;const double u=ease(s->t/T);hands[h].grip=mixed(s->a,s->b,u);return s->t>=T;};}
 static Grip mixed(const Grip& a,const Grip& b,double u){Grip g;for(int k=0;k<5;k++)for(int j=0;j<3;j++)g.bend[k][j]=a.bend[k][j]+(b.bend[k][j]-a.bend[k][j])*u;g.across=a.across+(b.across-a.across)*u;g.spread=a.spread+(b.spread-a.spread)*u;return g;}
 Task wait(double T){auto t=std::make_shared<double>(0);return [t,T](double dt)->int{*t+=dt;return *t>=T;};}
 Task now(std::function<int()> f){return [f](double){const int r=f();return r;};}
 void attach(int h,Thing t){
  hands[h].holds=t;hands[h].rel=inverse(pose(t))*hands[h].x;
  if(t.kind==tool)tools[t.i].carried=true;if(t.kind==part&&parts[t.i].where==lying){parts[t.i].where=carried;parts[t.i].falls=false;}
  if(t.kind==screw&&screws[t.i].where!=IN){screws[t.i].at=pose(t);screws[t.i].where=HAND;}}
 // Open the hand; what nothing holds any more falls.
 void let_go(int h){const Thing t=hands[h].holds;hands[h].holds={};if(!t||gripped(t))return;
  if(t.kind==part)released(t.i);
  if(t.kind==tool){auto& k=tools[t.i];k.carried=false;if(job.on&&job.tool==t.i)job.on=false;k.falls=norm(k.at.x-k.home.x)>.02;if(k.falls)say(fell,t);}
  if(t.kind==screw){auto& s=screws[t.i];if(s.where==HAND){s.where=DROPPED;s.rests=false;s.v={};say(fell,t);}}}
 Pose back_off(const Pose& x,int h,double d)const{const V to=unit(shoulder(body,h)-x.x);return {x.x+(to*.7-x.turn({0,0,1})*.3)*d,x.q};}
 void step_in(const std::vector<Reach>& l,int skip,std::vector<Task>& out,std::optional<V> work={},V front={}){
  // Computed when its turn comes: one more step only if arms do not reach from here.
  out.push_back(slowly([this,l,skip,work,front](double)->int{if(near_enough(l,skip)&&no_way(body,l,skip)<0&&(!work||(!darkness(body,*work,skip)&&norm(eye(body)-*work)>.33&&dot(phys::unit(eye(body)-*work),front)>.4)))return 1;Body b;see=work;facing_=front;const bool ok=stand(l,b,skip);see.reset();if(!ok){V t=l[0].p;return fail(t.y>2.02?far:blocked,{});}if(const int by=no_way(b,l,skip);by>=0)return fail(blocked,{part,by});soon={walk(b)};return 1;}));}
 // The part that no arm gets past for one of these places, from the best stance there is; -1: all can be reached.
 int no_way(const Body& b,const std::vector<Reach>& l,int skip)const{if(const int by=inside(b,skip);by>=0)return by;for(const auto& r:l){int by=-1;bool way_=false;for(int h=0;h<2&&!way_;h++)if(r.hand<0||r.hand==h){const int k=barred(b,r.p,h,skip);if(k<0)way_=true;else by=k;}if(!way_&&by>=0)return by;}return -1;}

 // ---------- to take, let go, put ----------
 // The hands go to where they hold it. If they would lie further away than he thought, he steps closer first.
 // What is light enough for one hand is taken with one where there is no place for the second.
 static constexpr double ONE=10;                        // kg that one hand holds for a while (estimate)
 bool one_hand(Thing t)const{return t.kind==part&&whole(t.i).mass<=ONE;}
 // Would both hands find a hold on it, for a man who stands like that?
 bool both_hold(Thing t,const Body& b){const Body was=body;body=b;bool ok=false;for(bool wide:{false,true}){bool all=true;for(int k=0;k<2&&all;k++){Pose x;all=grasp(k,t,true,x,wide)&&norm(wrist(x)-shoulder(body,k))<=is.reach+.02;}if((ok=all))break;}body=was;return ok;}
 Task take_hold(Thing t,int h,bool two,int tried,bool wide=false){return [this,t,h,two,tried,wide](double)->int{
    std::vector<Reach> l;bool near=true;for(int k=0;k<2;k++)if((two||k==h)&&!(hands[k].holds==t)){Pose x;if(!grasp(k,t,two,x,wide)){if(mate&&two&&!wide&&both_hold(t,body)){soon={take_hold(t,h,two,0,true)};return 1;}return two&&one_hand(t)?(soon={take_hold(t,h,false,0)},1):fail(far,t);}const V w=wrist(x);l.push_back({w,k});near&=norm(w-shoulder(body,k))<=is.reach+.02;}
    if(!near&&two&&!wide&&both_hold(t,body)){soon={take_hold(t,h,two,0,true)};return 1;}      // not where he thought, but from here he gets his arms over it
    if(!near){Body b;if(two)bulk={{t.i,pose(t)}};const bool can=tried<=2&&stand(l,b,t.kind==part?t.i:-1)&&!(mate&&two&&b.lie>.5);bulk.clear();if(can){soon={walk(b),take_hold(t,h,two,tried+1,wide)};return 1;}if(!two||wide)return two&&one_hand(t)?(soon={take_hold(t,h,false,0)},1):fail(far,t);soon={take_hold(t,h,two,0,true)};return 1;}
    for(int k=0;k<2;k++)if((two||k==h)&&!(hands[k].holds==t)){auto x=std::make_shared<Pose>();if(!grasp(k,t,two,*x,wide))return fail(far,t);
     soon.push_back(fingers_to(k,open_hand,.12));soon.push_back(reach(k,[this,x,k]{return back_off(*x,k,.10);}));soon.push_back(reach(k,[x]{return *x;}));
     soon.push_back(fingers_to(k,[this,x,k,t]{return fingers_on(*x,k,t);},.22));soon.push_back(now([this,k,t]{attach(k,t);say(done,t);return 1;}));}
    return 1;};}
 void take(int h,Thing t,bool one=false,bool stay=false,bool over=false){ // one: with this hand alone, if it is light enough; stay: only take hold, do not lift it
  todo.push_back(slowly([this,h,t,one,stay,over](double)->int{      // over: to lay it on its other side
   int hands_=1<<h;focus=t.kind==part&&parts[t.i].where==riding?+parts[t.i].root:t.kind==screw&&parts[screws[t.i].of].where!=fitted?std::max(-1,base(screws[t.i].of)):-1;const V c=t.kind==part?pose(t).at(whole(t.i).middle):t.kind==tool?grip_spot(t.i):pose(t).x;const int skip=t.kind==part?t.i:-1;
   if(t.kind==part&&parts[t.i].where==away)return fail(lost,t);
   if(t.kind==screw&&parts[screws[t.i].of].where==away)return fail(lost,t);
   const bool two=t.kind==part&&((mate&&attached(t.i)&&too_much(t.i))||(needs_two(t.i)&&!(one&&(one_hand(t)||(attached(t.i)&&holder(t.i))))));if(two&&mate){const auto only=[this]{while(todo.size()>1)todo.pop_back();};if(he_has(t)&&one){say(done,t);return 1;}if(one&&attached(t.i)){only();soon={he_holds(t)};return 1;}
    const bool turn_it=over&&parts[t.i].where==lying&&too_long(t.i);if(too_much(t.i)||turn_it){only();soon={we_take(t,turn_it)};if(parts[t.i].where==lying&&!stay)soon.push_back(we_lift(t));else soon.push_back(now([this,t]{say(done,t);return 1;}));return 1;}}
   if(two){hands_=3;if(whole(t.i).mass*9.81>is.heft&&!(attached(t.i)&&holder(t.i)))return fail(heavy,t,whole(t.i).mass);}
   for(int k=0;k<2;k++)if(hands_>>k&1&&busy_hand(k)&&!(hands[k].holds==t))return fail(full,hands[k].holds);
   job.on=false;std::vector<Reach> l;V out_=c;
   if(two)l=beside_it(t.i,pose(t),V{body.x,c.y,body.z}-c);
   else l={{out_+unit(V{body.x,1.3,body.z}-out_)*(t.kind==part?std::min(.12,.5*whole(t.i).far)+.05:.07),h}};
   std::vector<Task> go;const auto single=std::make_shared<bool>(false);
   go.push_back(slowly([this,l,t,h,skip,two,single](double)->int{
    Body b=body;if(two)bulk={{t.i,pose(t)}};if(two&&thin(t.i)>=0&&parts[t.i].where==lying){const Whole& w=whole(t.i);V m=pose(t).at(w.middle);m.y=w.far+.03;balls={{m,w.far}};}bool ok=near_enough(l,skip)&&crowded(body)<.6;
    if(!ok){if(two){// turn the two points with the place to stand
       bool found=false;for(int fine=0;fine<2&&!found;fine++){std::vector<std::pair<double,Body>> places;for(int k=0;k<(fine?16:8);k++){const V own=pose(t).turn({0,0,1});const double a=fine?std::atan2(own.x,own.z)+k*pi/8:k*pi/4;Body q;      // fine: along the sides of the thing itself and closer, only when none of the first places gives both hands a hold
        const V out{std::sin(a),0,std::cos(a)};const double most=edge(t.i,pose(t),out);for(double n:{0.,.15,.3,.45}){if(n>most+(fine?.32:0))break;const std::vector<Reach> m=beside_it(t.i,pose(t),out,n);if(stand(m,q,skip)){const double w=2*n+3*crowded(q)+std::hypot(q.x-body.x,q.z-body.z)+.8*std::abs(q.high-1.3*is.k)+q.lean+20*(arm_metal(shoulder(q,0),m[0].p,0,skip)+arm_metal(shoulder(q,1),m[1].p,1,skip));places.push_back({w,q});if(!fine)break;}}}
       // The nearest place from which both hands find a hold; if there is none, the nearest.
       std::sort(places.begin(),places.end(),[](const auto& a,const auto& c){return a.first<c.first;});if(!places.empty()&&!ok){b=places[0].second;ok=true;}
       for(const auto& p:places)if(both_hold(t,p.second)){b=p.second;found=true;break;}}}
     else ok=stand(l,b,skip);
     if(!ok&&two&&one_hand(t)){const V c=pose(t).at(whole(t.i).middle);ok=stand({{c+unit(V{body.x,1.3,body.z}-c)*(std::min(.12,.5*whole(t.i).far)+.05),h}},b,skip);*single=ok;}
     bulk.clear();balls.clear();if(!ok)return fail(far,t);soon={walk(b)};}
    bulk.clear();balls.clear();return 1;}));
   go.push_back([this,t,h,two,single](double)->int{soon={take_hold(t,h,two&&!*single,0)};return 1;});
   if(t.kind==tool)go.push_back(bring(t,[this,t]{Pose p=pose(t);p.x+=V{0,.05,0}+unit(V{body.x,p.x.y,body.z}-p.x)*.12;return p;}));
   if(t.kind==screw&&screws[t.i].where!=IN)go.push_back(bring(t,[this,t]{Pose p=pose(t);p.x+=V{0,.08,0};return p;}));
   if(t.kind==part&&parts[t.i].where==lying&&!stay){go.push_back(bring(t,[this,t]{Pose p=pose(t);p.x+=V{0,.06,0};return p;}));if(two&&thin(t.i)>=0){      // he rises with it, then turns it upright
    go.push_back([this](double)->int{if(body.lie>.5)return 1;flat_=true;Body up=body;up.lean=.05;up.high=std::max(1.25*is.k,body.high);soon={walk(up,true),now([this]{flat_=false;return 1;})};return 1;});
    go.push_back(bring_round(t,[this,t]{return frame(body)*carry(t);},1.2));}}
   soon=go;return 1;}));}
 V grip_spot(int i)const{const Tool& k=tools[i];return k.at.at({0,k.neck+k.ext,k.axial?0:k.lever});}
 bool grasp(int h,Thing t,bool two,Pose& x,bool wide=false)const{if(!thinks)return grip_of(h,t,two,x,wide);const auto [ok,p]=once(7,wide?9:1,[&]{Pose p=x;const bool ok=grip_of(h,t,two,p,wide);return std::pair<bool,Pose>(ok,p);});x=p;return ok;}
 bool grip_of(int h,Thing t,bool two,Pose& x,bool wide)const{      // wide: its ends are further apart than two arms reach
  const V from=shoulder(body,h);
  if(t.kind==control){x=on_tip(h,panel,{-1,0,0},from,-1);return true;}
  if(t.kind==tool){const Tool& k=tools[t.i];x=on_handle(h,k,k.at);return true;}
  if(t.kind==screw){const Screw& s=screws[t.i];const Pose p=pose(t);const V up=p.turn({0,1,0});x=on_tip(h,p.at({0,.5*head_high(s),0}),s.where==IN?-up:V{0,-1,0},from,-1,nullptr,1.2,head_wide(s));return true;}
  if(two){const V f=ahead(body);const V right=t.kind==part?along_it(t.i,pose(t),V{-f.z,0,f.x}):V{-f.z,0,f.x};double w;const double low=from_below(t.i,pose(t));const V in_=(h?right:-right)*std::sqrt(1-low*low)+V{0,thin(t.i)<0?0:std::max(.25,low),0};
   const V away_=pose(t).at(whole(t.i).middle)-chest(body);const double n=std::clamp(away_.x*f.x+away_.z*f.z-.40,0.,edge(t.i,pose(t),-f));if(!wide)return on_side(h,t.i,in_,from,x,w,-f*n)||on_side(h,t.i,unit(in_+V{0,.6,0}),from,x,w,-f*n);
   // Over the upper edge or from below, as wide as the shoulders; if there is no room round its edges, with flat hands against it.
   const Whole& p=whole(t.i);const Pose o=pose(t);const V c=o.at(p.middle),mine=h?-right:right;Pose q;double least=1e9;bool ok=false;
   for(double y:{-1.,1.})for(double s:{.30,.20,.40}){V rim=c;double far_=-1e9;for(V k:p.skin){const V g=o.at(k)-c;const double a=std::abs(dot(g,mine)-s),e=-y*g.y-4*std::max(0.,a-.03)-4*std::max(0.,norm(c+g-from)-is.reach+.08);if(a<.10&&e>far_){far_=e;rim=c+g;}}
    if(far_<-1e8)continue;V beside=rim-c;beside.y=0;if(on_side(h,t.i,{0,y,0},from,q,w,beside)&&w<least){least=w;x=q;ok=true;}}
   if(least>1)for(double s:{.30,.20})for(double y:{0.,-.12,.12})if(on_side(h,t.i,f,from,q,w,mine*s+V{0,y,0})&&w+1<least){least=w+1;x=q;ok=true;}
   return ok;}
  return on_part(h,t.i,from,x);}
 // How far the lowest point of a part is above what is under it.
 double above(int i)const{double least=9;const Pose p=pose_of(i);for(V q:whole(i).skin){const V x=p.at(q);least=std::min(least,x.y-ground(x.x,x.z,x.y+.05));}return least;}
 // Who holds a part just above a surface sets it down before he opens the hand.
 Task set_down(Thing t){auto go=std::make_shared<Task>();return [this,t,go](double dt)->int{
   if(!*go){if(t.kind!=part||!gripped(t)||attached(t.i))return 1;const double d=above(t.i);if(d<.002||d>.12)return 1;Pose p=pose(t);p.x.y-=d-.001;*go=bring(t,[p]{return p;},1.4);}
   return (*go)(dt);};}
 void release(int h){todo.push_back([this,h](double)->int{
   const Thing t=hands[h].holds;if(!t&&mate&&mate->hands[h].holds&&attached(mate->hands[h].holds.i)){mate->leaves=true;say(done,mate->hands[h].holds);return 1;}      // he goes as soon as it stays without him
   if(!t)return fail(empty,{});if(t.kind==part&&!attached(t.i)&&both_have(t)){const V c=pose(t).at(whole(t.i).middle);soon={we_put(t,c-V{2.6,0,2.6},c+V{2.6,0,2.6},0)};return 1;}if(job.on&&job.hand==h&&job.tool<0)job.on=false;
   if(t.kind==part&&both_have(t)){mate->leaves=true;std::vector<int> l;for(int g=0;g<2;g++)if(hands[g].holds==t)l.push_back(g);      // the other one holds it: whichever hands were on it are free for the work
    soon.clear();for(int g:l)soon.push_back(fingers_to(g,open_hand,.18));soon.push_back(now([this,t,l]{for(int g:l)hands[g].holds={};say(attached(t.i)&&!holder(t.i)?stays:done,t);return 1;}));for(int g:l){soon.push_back(reach(g,[this,g]{return back_off(hands[g].x,g,.10);}));soon.push_back(fingers_to(g,soft_hand,.15));}return 1;}

   soon.clear();if(!(hands[1-h].holds==t))soon.push_back(set_down(t));for(auto& x:std::vector<Task>{fingers_to(h,open_hand,.18),now([this,h,t]{note=none;let_go(h);if(note==none)say(t.kind==part&&parts[t.i].falls&&above(t.i)>.03?fell:t.kind==part&&attached(t.i)&&!holder(t.i)?stays:done,t);return 1;}),reach(h,[this,h]{return back_off(hands[h].x,h,.10);}),fingers_to(h,soft_hand,.15)})soon.push_back(x);return 1;});}
 // The top surface under a point.
 double ground(double x,double z,double below=9)const{double y=0;for(const auto& b:room)if(x>b.lo.x&&x<b.hi.x&&z>b.lo.z&&z<b.hi.z&&b.hi.y<=below)y=std::max(y,b.hi.y);return y;}
 V half(const Whole& p,Q q)const{const M m=basis(q);const V h=(p.hi-p.lo)*.5;return {std::abs(m.x.x)*h.x+std::abs(m.y.x)*h.y+std::abs(m.z.x)*h.z,std::abs(m.x.y)*h.x+std::abs(m.y.y)*h.y+std::abs(m.z.y)*h.z,std::abs(m.x.z)*h.x+std::abs(m.y.z)*h.y+std::abs(m.z.z)*h.z};}
 // A free place for a part, on its flattest side, near to where the mechanic stands. area: x, z, x, z and height.
 // The way across its broad sides, and which of them is up like this.
 static V across_it(const Whole& p){const V e=p.hi-p.lo;return e.x<=e.y&&e.x<=e.z?V{1,0,0}:e.y<=e.z?V{0,1,0}:V{0,0,1};}
 int face_up(int i,Q q)const{return dot(Pose{{},q}.turn(across_it(whole(i))),V{0,1,0})<0?-1:1;}
 // The same, on its other side, once round its long axis.
 Pose on_the_other_side(int i,const Pose& at)const{const Whole& w=whole(i);const V m=w.middle,e=w.hi-w.lo,along=flat_way(at.turn(e.x>=e.y&&e.x>=e.z?V{1,0,0}:e.y>=e.z?V{0,1,0}:V{0,0,1}));const Q q=normalized(rotation(along,pi)*at.q);Pose o{at.at(m)-basis(q)*m,q};o.x.y+=.05;return comes_to_lie(i,o);}
 bool spot(int i,V lo,V hi,double y,Pose& out_)const{const auto [ok,p]=once(3,1,[&]{Pose p=out_;const bool ok=free_spot(i,lo,hi,y,p);return std::pair<bool,Pose>(ok,p);});out_=p;return ok;}
 bool free_spot(int i,V lo,V hi,double y,Pose& out_)const{
  const Whole& p=whole(i);const V e=p.hi-p.lo;const V up=e.x<=e.y&&e.x<=e.z?V{1,0,0}:e.y<=e.z?V{0,1,0}:V{0,0,1};
  Q q;{const double c=up.y;if(c>.9)q={};else{const V a=cross(up,{0,1,0});q=rotation(a,pi/2);}}
  // Keep the side up that is up already.
  if(dot(pose_of(i).turn(up),V{0,1,0})<0)q=normalized(rotation({1,0,0},pi)*q);
  const V h=half(p,q);double least=1e9;
  for(double x=lo.x+h.x;x<=hi.x-h.x+1e-9;x+=.08)for(double z=lo.z+h.z;z<=hi.z-h.z+1e-9;z+=.08){bool ok=true;
   for(int k=0;k<int(parts.size())&&ok;k++){if(k==i||parts[k].where!=lying)continue;const Pose& ok_=parts[k].at;const Whole& o=whole(k);const V c=ok_.at(o.middle),g=half(o,ok_.q);if(std::abs(c.x-x)<g.x+h.x+.04&&std::abs(c.z-z)<g.z+h.z+.04&&std::abs(c.y-y)<g.y+2*h.y+.1)ok=false;}
   if(!ok)continue;const double d=std::hypot(x-body.x,z-body.z);if(d<least&&d>.3){least=d;out_={V{x,y+h.y+.002,z}-basis(q)*p.middle,q};}}
  return least<1e8;}
 void put(Thing t,V lo,V hi,double y,bool over=false,bool only=false){                    // on a mat, a bench or the floor
  todo.push_back(slowly([this,t,lo,hi,y,over,only](double)->int{      // over: on its other side than the last time; only: only where two can lay down what is too broad for one
   if(!gripped(t))return fail(empty,t);if(t.kind==part&&attached(t.i))return fail(sits,t);focus=-1;
   if(!as_other&&he_is_left_with(t)){if(mate->todo.empty())he_lays(t,lo,hi,y,over);soon={[this,t](double)->int{if(!mate->todo.empty())return 0;if(he_has(t))return fail(far,t);say(done,t);return 1;}};return 1;}
   if(t.kind==part&&both_have(t)){soon={we_put(t,lo,hi,y,over)};return 1;}
   auto to=std::make_shared<Pose>();Body b=body;std::vector<Reach> l;V c{};
   auto reach_it=[&]{c=t.kind==part?to->at(whole(t.i).middle):to->x;l.clear();if(t.kind==part&&thin(t.i)>=0&&hands[0].holds==t&&hands[1].holds==t){l=beside_it(t.i,*to,V{body.x,c.y,body.z}-c);for(auto& r:l)r.p.y+=.05;}else for(int h=0;h<2;h++)if(hands[h].holds==t)l.push_back({wrist(*to*hands[h].rel)+V{0,.03,0},h});b=body;return near_enough(l,-1)||stand(l,b);};
   if(t.kind==part){                                      // the first place that is free and from which it can be put down: anywhere there, else in one of the corners
    const bool turn_it=over&&parts[t.i].face&&[&]{Pose p;return !spot(t.i,lo,hi,y,p)||face_up(t.i,p.q)==parts[t.i].face;}();
    if(turn_it&&too_long(t.i))return fail(far,t);
    bool room_=false,got=false,kept_=false;Pose first_;const bool both=mate&&!as_other&&!he_has(t)&&too_broad(t.i)&&y<.3;const V m=(lo+hi)*.5;for(int k=0;k<5&&!got;k++){      // both: he comes to lay it down, so there has to be a place for him, too
    V a=lo,z=hi;if(k){(k&1?z:a).x=m.x;(k<3?z:a).z=m.z;}if(!spot(t.i,a,z,y,*to))continue;room_=true;if(turn_it)*to=on_the_other_side(t.i,*to);got=reach_it()||turn_it;
      if(got&&both){bool can;{const Pose lies=comes_to_lie(t.i,*to);const Laid laid(*this,t,lies);Body x,z_;can=two_sides(t,false,x,z_);}if(!can){if(!kept_){first_=*to;kept_=true;}got=false;}}}      // turned over it lies differently in the hands, see bring_round
    if(!got&&kept_&&only)return fail(far,t);
    if(!got&&kept_){*to=first_;got=reach_it()||turn_it;}
    if(!room_)return fail(full,{});if(const Pose p=turn_it?*to:comes_to_lie(t.i,*to);norm(p.at(whole(t.i).middle)-to->at(whole(t.i).middle))<.5){const Pose was=*to;*to=p;if(reach_it())got=true;else if(got){*to=was;reach_it();*to=p;}}      // it goes down until it lies by itself
    if(!got&&!stand({{c+V{0,.12,0},-1}},b))return fail(far,{});}
   else{if(t.kind==tool)*to=tools[t.i].home;
    else{const int n=t.i;to->x={tray_at.x+(n%34+.5)*.032,tray_at.y+.004,tray_at.z+(n/34+.5)*.032};to->q=frame_yz({1,0,0},{0,1,0});}
    if(!reach_it()&&!stand({{c+V{0,.12,0},-1}},b))return fail(far,{});}
   if(!near_enough(l,-1))soon.push_back(walk(b));
   soon.push_back(bring_well(t,[to]{Pose p=*to;p.x+=V{0,.10,0};return p;}));const std::size_t there=soon.size();soon.push_back(bring(t,[to]{return *to;},1.4));
   if(t.kind==part)soon.push_back([this,t,to](double)->int{const V m=whole(t.i).middle;if(norm(parts[t.i].at.at(m)-to->at(m))<.01)return 1;      // his arms end before it lies: he gets down closer to it
    const auto at=wrists_at(t,*to);Body g=body;if(needs_two(t.i))bulk={{t.i,*to}};const bool ok=stand(at,g,t.i);bulk.clear();if(ok){soon={walk(g,true),bring(t,[to]{return *to;})};return 1;}
    if(at.size()==2&&whole(t.i).mass*9.81<.2*is.one_hand)for(int h=0;h<2;h++){g=body;if(!stand({{at[h].p,at[h].hand}},g,t.i))continue;const int o=1-at[h].hand;      // light as it is, one hand goes further down with it than two
     soon={fingers_to(o,open_hand,.14),now([this,o]{hands[o].holds={};return 1;}),reach(o,[this,o]{return back_off(hands[o].x,o,.10);}),walk(g,true),bring(t,[to]{return *to;})};return 1;}
    g=body;const auto low_=floor_map(.20,true,false);double least=strain(g,at);for(double back:{0.,-.12,-.24,.12})for(double by:{0.,.15,-.15})for(double low:{0.,.15,.3,.45,.6})for(double lean:{body.lean,.22,.42})for(double turn_:{0.,.5,-.5,1.,-1.}){Body q=body;q.yaw+=turn_;const V f=ahead(q);q.x+=-f.x*back-f.z*by;q.z+=-f.z*back+f.x*by;q.high=std::max(is.crouch,body.high-low);q.lean=lean;if(low_[cell(q.x,q.z)]==2&&low_[cell(body.x,body.z)]!=2)continue;const double v=std::max(strain(q,at),is.reach-.03)+4*std::max(0.,in_himself(t.i,*to,q))+.02*low+.02*std::hypot(back,by)+.02*std::abs(turn_);if(v<least-1e-6){least=v;g=q;}}
    soon={slide(g),bring(t,[to]{return *to;})};return 1;});
   for(int h=0;h<2;h++)if(hands[h].holds==t){soon.push_back(fingers_to(h,open_hand,.16));soon.push_back(now([this,h,t]{if(!(hands[h].holds==t))return 1;hands[h].holds={};if(!gripped(t)){
     if(t.kind==part){auto& p=parts[t.i];p.face=face_up(t.i,pose(t).q);p.where=lying;p.falls=true;p.quiet=0;p.v=p.w={};}
     if(t.kind==tool){auto& k=tools[t.i];k.at=k.home;k.carried=k.falls=false;k.version=touch();}
     if(t.kind==screw){screws[t.i].where=TRAY;screws[t.i].version=touch();}}say(done,t);return 1;}));}
   for(int h=0;h<2;h++)if(hands[h].holds==t){soon.push_back(reach(h,[this,h]{Pose p=back_off(hands[h].x,h,.12);p.x.y+=.05;return p;}));soon.push_back(fingers_to(h,soft_hand,.12));}
   if(t.kind==part&&mate&&!as_other&&!he_has(t)&&too_broad(t.i)&&y<.3){const std::vector<Task> rest(soon.begin()+there,soon.end());soon.resize(there);soon.push_back(he_joins(t,*to,only));      // low down the other one takes the other side; if he does not get there, one does what he can
    soon.push_back([this,t,to,rest](double)->int{if(settled_&&both_have(t))soon={we_lower(t,*to)};else soon=rest;return 1;});}
   return 1;}));}
 // Screws go into the bag at the belt and come out of it.
 V bag(int h)const{return frame(body).at({h?.21:-.21,.90,.10});}
 void stow(int h){todo.push_back([this,h](double)->int{Thing t=hands[h].holds;int j=t.kind==screw?t.i:-1;const bool from_tool=t.kind==tool&&tools[t.i].screw>=0;
   if(from_tool)j=tools[t.i].screw;if(j<0)return fail(empty,{});const int g=from_tool&&!busy_hand(1-h)?1-h:h;
   if(from_tool&&g==h){                                   // the other hand is busy: hold the socket over the bag, and the screw slides out
    const Pose was=tools[t.i].at;soon={bring(t,[this,h]{return Pose{bag(h)+V{0,.07,0},frame_yz({0,1,0},ahead(body))};}),wait(.25),now([this,j,t]{tools[t.i].screw=-1;screws[j].where=POUCH;screws[j].version=touch();say(done,{screw,j});return 1;}),bring(t,[was]{return was;})};return 1;}
   if(from_tool){
    soon={reach(g,[this,j,g]{const Pose o=pose(Thing{screw,j});return on_tip(g,o.at({0,.5*head_high(screws[j]),0}),o.turn({0,1,0})*-1.,shoulder(body,g),-1,nullptr,1.7,head_wide(screws[j]));}),fingers_to(g,[this,g,j]{return fingers_on(hands[g].x,g,{screw,j});},.12),
     now([this,g,j,t]{tools[t.i].screw=-1;screws[j].where=HAND;attach(g,{screw,j});return 1;})};}
   const Thing s{screw,j};soon.push_back(bring(s,[this,g]{return Pose{bag(g)+V{0,.05,0},normalized(frame(body).q*rest(g).q)}*inverse(Pose{{},hands[g].rel.q});}));
   soon.push_back(fingers_to(g,open_hand,.10));soon.push_back(now([this,g,j,s]{hands[g].holds={};screws[j].where=POUCH;screws[j].version=touch();say(done,s);return 1;}));soon.push_back(fingers_to(g,soft_hand,.10));return 1;});}
 void fetch(int h,int j,bool fresh){todo.push_back([this,h,j,fresh](double)->int{
   Screw& s=screws[j];if(busy_hand(h))return fail(full,hands[h].holds);if(s.where==IN&&s.t->turns>0)return fail(sits,{screw,j});
   if(s.where==POUCH||fresh){soon={fingers_to(h,open_hand,.10),reach(h,[this,h]{Pose p=hands[h].x;p.q=frame(body).q*rest(h).q;p.x=bag(h);return p;}),now([this,h,j,fresh]{Screw& s=screws[j];if(fresh)bench::fresh(world,bench_,j);s.unsure=1;s.at={hands[h].x.at(hand_point(h,pinch_spot(head_wide(s)))),hands[h].x.q*rotation({1,0,0},.8)};s.where=HAND;attach(h,{screw,j});return 1;}),
     fingers_to(h,[this,h,j]{return fingers_on(hands[h].x,h,{screw,j});},.18),now([this,j]{say(done,{screw,j});return 1;})};}
   else{take(h,{screw,j});}
   return 1;});}

 // ---------- off and on ----------
 // About how long practised hands need for the part alone, s: to it and away, and for each of its screws tool, reach and turning. Measured on complete jobs of this solver (estimate).
 double takes(int i,bool on)const{return 40+(on?70:40)*double(parts[i].screws.size());}
 std::vector<Reach> wrists_at(Thing t,const Pose& p)const{std::vector<Reach> l;for(int h=0;h<2;h++)if(hands[h].holds==t)l.push_back({wrist(p*hands[h].rel),h});return l;}
 void pull(int i,V dir){todo.push_back(slowly([this,i,dir](double)->int{
   const Thing t{part,i};if(!gripped(t))return fail(empty,t);if(!attached(i))return fail(off,t);
   if(const Thing w=holder(i))return fail(w.kind==screw?held:sits,w);
   if(lift<.02)for(int k:whole(i).m)if(lowest(k)<.03)return fail(bears,t);
   const bool two=hands[0].holds==t&&hands[1].holds==t;const double kilos=whole(i).mass;const bool us=mate&&(he_has(t)||too_much(i));if(us&&!both_have(t)){for(const auto& h:hands)if(h.holds&&!(h.holds==t))return fail(full,h.holds);soon={we_take(t),[this,i,dir](double)->int{pull(i,dir);soon={todo.back()};todo.pop_back();return 1;}};return 1;}
   if(!us&&kilos*9.81>(two?is.heft:is.heft*.55))return fail(heavy,t,kilos);
   const Way w=norm(dir)>.5?way(i,unit(dir),going(i)):way_out(i);pull_way[0]=w.dir.x;pull_way[1]=w.dir.y;pull_way[2]=w.dir.z;pull_way[3]=w.free;
   const Pose at=pose_of(i);
   if(!is_out(w,i)){soon={wait(.5),now([this,w]{return fail(blocked,w.stop<0?Thing{}:Thing{part,w.stop},w.free);})};return 1;}
   if(us){soon={we_pull(i,w,at)};return 1;}
   const V end=at.x+w.end(),mid=at.x+w.dir*w.free;const bool bent=w.after>0;
   soon={now([this,i]{come_off(i,carried);return 1;})};
   // The body goes along when the arms alone do not get there.
   const auto l=wrists_at(t,{end,at.q});
   if(two)bulk={{i,{end,at.q}}};const bool close_=crowded(body)>.2;bulk.clear();if(strain(body,l)>is.reach-.02||close_)soon.push_back([this,l,i,end,at](double)->int{Body b;if(needs_two(i))bulk={{i,{end,at.q}}};const bool ok=stand(l,b,i);bulk.clear();if(!ok)return 1;Body q=body;q.x=b.x;q.z=b.z;q.yaw=b.yaw;q.high=b.high;q.lean=b.lean;auto steps=std::make_shared<Body>(q);soon={slide(*steps)};return 1;});
   if(bent)soon.push_back(bring(t,[mid,at]{return Pose{mid,at.q};},1.6));
   soon.push_back(bring(t,[end,at]{return Pose{end,at.q};},1.6));soon.push_back(now([this,t]{say(done,t);return 1;}));return 1;}));}
 // A shift of the feet while the hands stay where they are.
 // Up or down at speed v. Where one knee goes to the floor or leaves it, a leg swings through a long way: that part is slow.
 double knees(double to,double v,double dt)const{const double y=body.high,d=to-y,y_=y/is.k;const bool kneels=y_<.955&&y_>.895&&(d<0?y_>.90:y_<.95);return y+std::clamp(d,-(kneels?.2:v)*dt,(kneels?.2:v)*dt);}
 Task slide(Body g){auto t=std::make_shared<double>(0);const double most=1.8+std::hypot(g.x-body.x,g.z-body.z)/.6+std::abs(std::remainder(g.yaw-body.yaw,2*pi))/2+std::max(std::abs(g.high-body.high),std::abs(g.lean-body.lean))/.6;
  return [this,g,t,most](double dt)->int{*t+=dt;if(*t>most)return 1;       // an arm that holds on to the car lets the body go only so far
   auto to=[&](double& x,double y,double v){x+=std::clamp(y-x,-v*dt,v*dt);return std::abs(y-x)<1e-4;};const double d=std::hypot(g.x-body.x,g.z-body.z);body.step+=std::min(d,.6*dt);
   if(d>1e-6){const double s=std::min(1.,.6*dt/d);body.x+=(g.x-body.x)*s;body.z+=(g.z-body.z)*s;}const double y=std::remainder(g.yaw-body.yaw,2*pi);body.yaw+=std::clamp(y,-2.*dt,2.*dt);body.high=knees(g.high,.6,dt);const bool a=std::abs(g.high-body.high)<1e-4,b=to(body.lean,g.lean,.6);return d<1e-3&&std::abs(y)<.02&&a&&b;};}
 void fit(int i){todo.push_back(slowly([this,i](double)->int{
   const Thing t{part,i};if(!gripped(t))return fail(empty,t);if(attached(i))return fail(seated,t);if(!as_other&&he_is_left_with(t))return fail(far,t);const int own=parts[i].twin<0?i:parts[i].twin;const Part& p=parts[own];
   if(own!=i&&attached(own))return fail(sits,{part,own});
   int n=-1;const int b=target(own,&n);if(b==-3)return fail(nothing,{part,n});if(b==i)return fail(nothing,t);
   {const std::vector<int> l=own==i?whole(i).m:std::vector<int>{own};for(int u:p.users)if(attached(u)&&base(u)==b&&!stays_behind(u,l))return fail(sits,{part,u});}
   // How it would come off again is how it goes on.
   const Where was=parts[own].where;const int root_=parts[own].root;const Pose lay=parts[own].at;focus=b;
   const std::vector<int> all=own==i?whole(i).m:std::vector<int>{own};Way w;
   {Part& q=parts[own];const auto back_=[&]{for(int k:all)if(k!=own){parts[k].where=riding;parts[k].root=own;}q.where=was;q.root=root_;q.at=lay;joints++;};struct Then{const std::function<void()> f;~Then(){f();}} then_{back_};      // as if it were on already
    q.where=b<0?fitted:riding;q.root=b<0?-1:b;for(int k:all)if(k!=own){parts[k].where=q.where;parts[k].root=q.root;}joints++;w=way_out(own);if(!is_out(w,own))return fail(blocked,w.stop<0?Thing{}:Thing{part,w.stop},w.free);}
   const Pose at=frame_at(b,p.group)*p.seat;const Pose before{at.x+w.end(),at.q},mid{at.x+w.dir*w.free,at.q};const bool bent=w.after>0;
   if(both_have(t)){minded={at.at(p.s.middle)};soon={we_fit(i,own,b,w,at)};return 1;}
   auto l=wrists_at(t,before);for(const auto& r:wrists_at(t,at))l.push_back(r);
   const bool round=thin(i)>=0&&hands[0].holds==t&&hands[1].holds==t;if(round){l=beside_it(i,at,w.end());for(const auto& r:beside_it(i,before,w.end()))l.push_back(r);}
   // The eyes go to where the screws of it will sit.
   minded.clear();for(int j:p.screws)minded.push_back(at.at(p.seat.back(screws[j].pos)));if(minded.empty())minded={at.at(p.s.middle)};
   if(needs_two(i))bulk={{i,at},{i,before}};struct Free{std::vector<std::pair<int,Pose>>& b;~Free(){b.clear();}} free_{bulk};
   if(round&&body.lie<.5&&(body.lean>.1||body.high<1.2*is.k)){Body up=body;up.lean=.05;up.high=std::max(1.25*is.k,body.high);soon.push_back(walk(up,true));}
   if(round)soon.push_back(bring_round(t,[this,t,at,w]{V out_=w.end();out_.y=0;const Q face=rotation({0,1,0},std::atan2(-out_.x,-out_.z));Pose p=frame(body)*Pose{{},normalized(inverse(Pose{{},face}).q*at.q)};const V m=whole(t.i).middle;p.x=frame(body).at({0,std::min(.98*is.k,body.high-.18),.30+whole(t.i).far*.62})-basis(p.q)*m;return p;},1.2));
   Body to=body;if(!near_enough(l,i)||crowded(body)>.2){if(!stand(l,to,i)&&!stand({{at.at(p.s.middle)+w.dir*(.6*p.s.far),-1}},to,i))return fail(far,t);}
   // Where one stance for the whole way would put his face into the thing: first at arm's length in front of its place, then along with it.
   std::optional<Body> then;if(needs_two(i)&&crowded(to)>.2){const auto grips=[&](const Pose& p_){return round?beside_it(i,p_,w.end()):wrists_at(t,p_);};Body a,b;
    bulk={{i,before}};const bool ok=stand(grips(before),a,i)&&crowded(a)<crowded(to);bulk={{i,at}};if(ok&&stand(grips(at),b,i)){to=a;then=b;}bulk={{i,at},{i,before}};}
   if(std::hypot(to.x-body.x,to.z-body.z)+std::abs(to.high-body.high)+std::abs(to.lean-body.lean)>1e-6)soon.push_back(walk(to));
   soon.push_back(bring_well(t,[before]{return before;}));if(bent)soon.push_back(bring(t,[mid]{return mid;},1.4));if(then){Body up=to;up.high=then->high;up.lean=then->lean;soon.push_back(slide(up));soon.push_back(slide(*then));}soon.push_back(bring(t,[at]{return at;},1.8));
   soon.push_back(seats(i,own,b,at,mate?4:0));return 1;}));}
 // It sits only where it has come to. Where the arms ended before that, he goes along with it once more (with two; one alone still jumps the last bit, as before).
 Task seats(int i,int own,int b,Pose at,int more){return now([this,i,own,b,at,more]{const Thing t{part,own},in{part,i};if(more>0&&gripped(in)&&norm(pose(in).x-at.x)>.004){soon={bring(in,[at]{return at;}),seats(i,own,b,at,more-1)};return 1;}
   if(own!=i)exchange(own,i);settle_on(own,b);hold_on();say(hangs(own)?stays:done,t);return 1;});}
 void settle_on(int own,int b){const std::vector<int> all=whole(own).m;for(int k:all){Part& p=parts[k];p.where=b<0?fitted:riding;p.root=b<0?-1:b;p.version=touch();for(int j:p.screws)if(k==own&&screws[j].t->good<=0)bench::fresh(world,bench_,j);}joints++;}
 // The new part takes the place of the old one in the list, which lies where it lay under the number of the box.
 int swapped=-1;
 void exchange(int own,int i){Part& a=parts[own];Part& b=parts[i];std::swap(a.at,b.at);std::swap(a.where,b.where);std::swap(a.falls,b.falls);std::swap(a.mass,b.mass);b.version=touch();joints++;for(auto& h:hands)if(h.holds==Thing{part,i})h.holds.i=own;for(auto& q:parts)if(q.where==riding&&q.root==own)q.root=i;swapped=i;}

 // The new one out of its box, when the old one lies bare: from now on it is the one that all speak of, and small parts can be fitted to it on the mat.
 bool unpack(int i){const int own=parts[i].twin;if(own<0||(parts[own].where!=lying&&parts[own].where!=away))return false;for(const auto& q:parts)if(q.where==riding&&q.root==own)return false;for(const auto& h:hands)if(h.holds==Thing{part,own})return false;exchange(own,i);parts[own].version=touch();return true;}

 // ---------- tools and screws ----------
 // What is on the tool: its size in mm, plus 1000 times the kind of head it goes into: 0 a socket or a jaw over the head, else the number of the head.
 static double fitting(const Screw& s){return s.size+(s.head>NUT?1000*s.head:0);}
 bool suits(const Tool& k,const Screw& s)const{return (k.heads>>s.head&1)&&std::abs(k.size-fitting(s))<.01;}
 Pose on_screw(const Tool& k,const Screw& s,double angle,double off_=0)const{const V a=outward(s),u=across(a),v=cross(a,u);
  // The middle of the handle is neck+ext above the head, on the left of u by the angle, right-handed about the outward axis.
  return {top(s)+a*off_,frame_yz(a,u*std::cos(angle)+v*std::sin(angle))};(void)k;}
 // Free room for the handle round the axis: the best run of angles, and who is in the way when there is none.
 struct Sweep {double lo=0,hi=0,score=-1;int stop=-1;};
 std::vector<V> handle(const Tool& k,double ext)const{std::vector<V> p;const std::size_t n=std::max<std::size_t>(1,k.s.skin.size()/70);for(std::size_t i=0;i<k.s.skin.size();i+=n){V q=k.s.skin[i];p.push_back(q.y>.02||!k.bits?V{q.x,q.y+ext,q.z}:q);}
  if(k.bits)for(double y=.03;y<k.neck+ext;y+=.02)p.push_back({0,y,.011});
  if(!k.axial){p.push_back({0,k.neck+ext+.05,k.lever});p.push_back({0,k.neck+ext-.03,k.lever});}else p.push_back({0,k.neck+ext+.07,0});return p;}
 Sweep sweep(const Tool& k,const Screw& s,double ext)const{return once(8,6,[&]{return room_for(k,s,ext);});}
 Sweep room_for(const Tool& k,const Screw& s,double ext)const{
  constexpr int N=36;bool ok[N];int votes[N];double air[N];const auto pts=handle(k,ext);const V c=top(s);
  for(int a=0;a<N;a++){const Pose p=on_screw(k,s,a*2*pi/N);ok[a]=true;votes[a]=-1;
   // A screw is put in through a hole: next to its axis the two parts that it joins leave room for a socket, also where a panel is drawn closed.
   for(V q:pts){const V w=p.at(q);int by=-1;const bool hole=std::hypot(q.x,q.z)<head_wide(s)+.004;const double g=metal(w,.004,hole?s.of:-1,hole?s.onto:-1,&by);if(g<-.0005||walls(w,.01)<.004){ok[a]=false;votes[a]=by;break;}}
   air[a]=ok[a]?std::min(metal(p.at({0,k.neck+ext,k.lever}),.2),walls(p.at({0,k.neck+ext,k.lever}),.2)):0;
   if(k.axial){for(int b=1;b<N;b++){ok[b]=ok[0];votes[b]=votes[0];air[b]=air[0];}break;}}
  (void)c;Sweep best;const int all=int(std::count(ok,ok+N,true));if(!all){std::map<int,int> n;for(int v:votes)n[v]++;int m=0;for(auto [v,x]:n)if(v>=0&&x>m){m=x;best.stop=v;}return best;}
  if(all<N)for(int v:votes)if(v>=0)best.stop=v;
  for(int a=0;a<N;a++){if(!ok[a])continue;int n=1;double sum=air[a];while(n<7&&ok[(a+n)%N]){sum+=air[(a+n)%N];n++;}
   const V h=on_screw(k,s,(a+.5*(n-1))*2*pi/N).at({0,k.neck+ext,k.lever});
   const double v=.6*std::min(n,7)/7.+1.5*sum/n+.25*(1-std::min(1.,std::abs(h.y-1.05)))+.12*std::hypot(h.x,h.z*.4);if(v>best.score){best.score=v;best.lo=a*2*pi/N;best.hi=(a+n-1)*2*pi/N;}}
  if(all==N&&k.axial){best.lo=0;best.hi=pi/2.2;}return best;}
 void set_on(int h,int j){todo.push_back(slowly([this,h,j](double)->int{
   const Thing t=hands[h].holds;Screw& s=screws[j];const Thing me{screw,j};
   if(parts[s.of].where==away||parts[s.of].where==carried)return fail(nothing,{part,s.of});focus=std::max(-1,base(s.of));
   if(t.kind==screw){                                     // start a screw in its hole
    if(t.i!=j)return fail(wrong,me);if(s.onto!=s.of&&(base(s.onto)!=base(s.of)&&s.onto!=base(s.of)))return fail(nothing,{part,attached(s.onto)?s.of:s.onto});return grab_screw(h,j,true);}
   if(s.where!=IN&&!(t.kind==tool&&tools[t.i].screw==j))return fail(nothing,me);
   const bool start=s.where!=IN;if(start){if(s.t->good<=0)return fail(broke,me);if(s.onto!=s.of&&(base(s.onto)!=base(s.of)&&s.onto!=base(s.of)))return fail(nothing,{part,attached(s.onto)?s.of:s.onto});}
   if(!t)return grab_screw(h,j,false);
   if(t.kind!=tool)return fail(full,t);
   Tool& k=tools[t.i];if(k.gauge)return fail(wrong,me);if(!suits(k,s))return fail(wrong,me,std::fmod(k.size,1000));if(s.t->good<=0)return fail(broke,me);
   Sweep w=sweep(k,s,k.ext);double ext=k.ext;const double least=k.ratchet||k.axial?.15:.5;
   if(w.score<0||(w.hi-w.lo<least&&!k.impact)){bool got=false;if(k.bits)for(double e:k.longer){const Sweep q=sweep(k,s,e);if(q.score>=0&&(q.hi-q.lo>=least||k.impact)){w=q;ext=e;got=true;break;}}
    if(!got){return fail(blocked,w.stop<0?Thing{}:Thing{part,w.stop});}}
   double mid=.5*(w.lo+w.hi);const Pose at=on_screw(k,s,mid);
   std::vector<Reach> l;const V g=at.at({0,k.neck+ext,k.axial?0:k.lever});l.push_back({g+unit(V{body.x,1.3,body.z}-g)*.06,h});
   if(ext!=k.ext){soon.push_back(change_bit(h,t.i,k.size,ext));}
   step_in(l,-1,soon,top(s)+outward(s)*.03,outward(s));
   soon.push_back([this,h,j,t,mid](double)->int{const Tool& k=tools[t.i];const Pose at=on_screw(k,screws[j],mid,.07);Pose x=on_handle(h,k,at);
     const Pose rel=inverse(at)*x;soon={bring_so(h,t,at,rel),bring(t,[this,j,t,mid]{return on_screw(tools[t.i],screws[j],mid);},1.3)};return 1;});
   if(start)soon.push_back(now([this,j,t]{if(!put_in(j))return fail(broke,{screw,j});tools[t.i].screw=-1;return 1;}));
   soon.push_back(now([this,h,j,t,w,mid]{job.on=true;job.tool=t.i;job.screw=j;job.hand=h;job.angle=mid;job.lo=w.lo;job.hi=w.hi;job.lifted=job.torque=0;job.first=-1;went_from(0);job.both=hands[1-h].holds==t;say(done,{screw,j});return 1;}));
   return 1;}));}
 // The hand takes another hold of the same handle.
 Task shift(int h,Thing t,Pose rel){struct S {Pose a;double t=0;bool on=false;};auto s=std::make_shared<S>();return [this,h,t,rel,s](double dt)->int{if(!s->on){s->on=true;s->a=hands[h].rel;}s->t+=dt;const double u=ease(s->t/.25);hands[h].rel={s->a.x+(rel.x-s->a.x)*u,part_way(s->a.q,rel.q,u)};hold_on();if(s->t<.25)return 0;hands[h].grip=fingers_on(hands[h].x,h,t);return 1;};}
 // Thumb and fingers on the head of a screw. Where the thumb finds no room beside the metal, the hand tries it from another side.
 Pose on_head(int h,int j,double freely,double* cost)const{
  const Screw& s=screws[j];const V a=outward(s),c=head(s)+a*(.5*head_high(s)),from=shoulder(body,h);std::vector<Q> tried;Pose best;double least=1e9;
  for(int k=0;k<6;k++){double w=1e9;const Pose x=on_tip(h,c,-a,from,-1,&w,freely,head_wide(s),&tried);if(w>1e8)break;tried.push_back(x.q);
   const Grip g=fingers_on(x,h,{screw,j});const Pose o=pose(Thing{screw,j});double miss=0;for(int f:{0,1,2}){V p[4];bones(f,g.bend[f],g.across,g.spread,p);const double e=off_thing({screw,j},o,x.at(hand_point(h,p[2]+(p[3]-p[2])*.85)))-fingers()[f].r;miss+=(f==2?.4:1)*std::max(0.,std::abs(e)-.0015);}
   const double v=w+150*miss;if(v<least){least=v;best=x;if(cost)*cost=w;}if(miss<.001)break;}
  return best;}
 // How far a screw leans when its thread bites, rad: what an eye can judge, and what a hand is off that has to find the hole without it (estimates).
 // Turned back until it drops it has found the way of the hole itself, see come_out.
 double leaning(int j)const{const V p=top(screws[j]);return .026+.10*unseen(between(p,eyes(),.35),{{p,1}},eyes());}
 bool put_in(int j){Screw& s=screws[j];if(!bench::bite(world,bench_,j,.02,leaning(j)*s.unsure))return false;bench::treat(world,bench_,j,1,0);s.anew=true;s.where=IN;s.version=touch();joints++;return true;}      // cleaned and oiled
 // The other hand sets the screw that it holds into the tool, where a little grease keeps it: for holes that no fingers reach.
 void load(int g){todo.push_back([this,g](double)->int{const Thing t=hands[1-g].holds,s{screw,hands[g].holds.i};if(hands[g].holds.kind!=screw)return fail(empty,{});if(t.kind!=tool||job.on)return fail(empty,{});
   if(tools[t.i].gauge||!suits(tools[t.i],screws[s.i]))return fail(wrong,s);if(tools[t.i].screw>=0)return fail(full,{screw,tools[t.i].screw});
   const auto in=[this,t,s](double d){return tools[t.i].at*Pose{{0,-.5*head_high(screws[s.i])-d,0},{}};};
   soon={bring(s,[in]{return in(.04);}),bring(s,[in]{return in(0);},1.3),now([this,g,t,s]{hands[g].holds={};screws[s.i].where=BIT;tools[t.i].screw=s.i;screws[s.i].version=touch();say(done,s);return 1;}),fingers_to(g,open_hand,.10),fingers_to(g,soft_hand,.10)};return 1;});}
 int grab_screw(int h,int j,bool start){
   const Screw& s=screws[j];if(start&&s.t->good<=0)return fail(broke,{screw,j});
   // The wrist comes along the screw. Where there is no room for the hand like that, it comes from the side where there is: he sees that before he goes there.
   const V a=outward(s),c=top(s);V from=c+a*.09;const Body here=body;double least=1e9;
   for(int k=0;k<7&&least>.055;k++){const V u=across(a),v=cross(a,u),d=k==0?a:unit(a*.35+u*std::cos(k*pi/3)+v*std::sin(k*pi/3));const std::vector<Reach> l={{c+d*.09,h}};Body b=here;
    if(!near_enough(l,-1)||no_way(here,l,-1)>=0){see=c+a*.03;facing_=a;const bool ok=stand(l,b,-1);see.reset();if(!ok||no_way(b,l,-1)>=0)continue;}
    body=b;const auto tries=[&](double freely){return once(9,12,[&]{return hand_hit(on_head(h,j,freely,nullptr),h,-1);});};double hit=tries(.9);if(hit>.055)hit=tries(1.7);body=here;if(hit<least-1e-4){least=hit;from=c+d*.09;}}
   std::vector<Reach> l={{from,h}};step_in(l,-1,soon,c+a*.03,a);
   soon.push_back([this,h,j,start](double)->int{Screw& s=screws[j];const V a=outward(s);double cost;Pose x=on_head(h,j,.9,&cost);
     if(hand_hit(x,h,-1)>.055)x=on_head(h,j,1.7,&cost);      // no room as the wrist likes it: from the side
     if(hand_hit(x,h,-1)>.055)return fail(blocked,hand_meets(x,h));
     auto tip=std::make_shared<Pose>(x);const Thing me{screw,j};const Pose seat{head(s),frame_yz(a,across(a))};
     if(start){soon={bring_so(h,me,Pose{seat.x+a*.05,seat.q},inverse(seat)*x),bring(me,[seat]{return seat;},1.3)};}
     else soon={fingers_to(h,open_hand,.10),reach(h,[tip,a]{return Pose{tip->x+a*.07,tip->q};}),reach(h,[tip]{return *tip;})};
     soon.push_back(fingers_to(h,[this,h,j]{return fingers_on(hands[h].x,h,{screw,j});},.15));
     soon.push_back(now([this,h,j,start]{if(start&&!put_in(j))return fail(broke,{screw,j});
      hands[h].holds={screw,j};hands[h].rel=inverse(pose(Thing{screw,j}))*hands[h].x;
      job.on=true;job.tool=-1;job.screw=j;job.hand=h;job.angle=0;job.lo=-1.0;job.hi=1.0;job.lifted=job.torque=0;job.first=-1;went_from(0);job.both=false;finger_home=hands[h].x;finger_first=finger_home.q;finger_at=head(screws[j]);say(done,{screw,j});return 1;}));
     return 1;});
   return 1;}
 Pose finger_home;V finger_at{};Q finger_first{};                        // the hand and the head of the screw when the fingers took it
 Task change_bit(int h,int i,double size,double ext){auto t=std::make_shared<double>(0);auto from=std::make_shared<Pose>(),hold=std::make_shared<Pose>();return [this,h,i,size,ext,t,from,hold](double dt)->int{
   const int g=1-h;Tool& k=tools[i];if(*t==0){*from=hands[g].x;if(!busy_hand(g))*hold=inverse(k.at)*on_tip(g,k.at.at({0,-.01,0}),k.at.turn({0,1,0}),shoulder(body,g),-1);}*t+=dt;if(!busy_hand(g)){const double u=*t<.6?ease(*t/.6):1;const Pose x=k.at**hold;hands[g].x={from->x+(x.x-from->x)*u,part_way(from->q,x.q,u)};if(*t-dt<.6&&*t>=.6)hands[g].grip=fingers_round(hands[g].x,g,{tool,i},k.at.at({0,-.01,0}));}
   if(*t<1.6)return 0;{const double d=ext-k.ext;k.at.x+=k.at.turn({0,-d,0});for(auto& o:hands)if(o.holds==Thing{tool,i})o.rel.x.y+=d;}      // the handle stays in the hand, the head goes out
   k.size=size;k.ext=ext;k.version=touch();return 1;};}
 void socket(int h,double size,double ext){todo.push_back([this,h,size,ext](double)->int{const Thing t=hands[h].holds;if(t.kind!=tool)return fail(empty,{});if(busy_hand(1-h)&&tools[t.i].bits)return fail(full,hands[1-h].holds);
   if(tools[t.i].size==size&&tools[t.i].ext==ext)return 1;soon={change_bit(h,t.i,size,ext),now([this,t]{say(done,t);return 1;})};return 1;});}
 void scale(int h,double set){todo.push_back([this,h,set](double)->int{const Thing t=hands[h].holds;if(t.kind!=tool||!tools[t.i].reads)return fail(empty,{});if(set>tools[t.i].most||set<tools[t.i].least)return fail(beyond,t,set);
   soon={wait(2.2),now([this,t,set]{tools[t.i].set=set;tools[t.i].version=touch();say(done,t,set);return 1;})};return 1;});}
 // N m that the hands put on the screw now.
 double strength()const{if(job.tool<0)return PINCH*2*std::max(.004,head_wide(screws[job.screw]));const Tool& k=tools[job.tool];if(k.impact)return k.most;
  return std::min(k.most,(k.axial?.032:k.lever)*(light>0?light:job.both?is.with_weight:is.one_hand));}
 // A light hand goes by the look of the screw: on a thin one it pulls less, about a quarter of what a screw of that thickness takes (estimate, steel 8.8).
 double gentle(double most)const{if(most<=0||job.tool<0||tools[job.tool].axial)return most;const double d=screws[job.screw].diameter;return std::min(most,.012*d*d*d/std::max(.02,tools[job.tool].lever));}
 double light=0;                                          // N: a hand that runs a screw down and stops where it sits pulls no harder
 // A lock that is stronger than the shank cannot be overcome with a wrench, like a pin through the nut: it is drawn out first.
 bool pinned(int j)const{const auto& t=*screws[j].t;return t.holds()&&t.holds_back()>.2*t.ultimate*t.d;}
 void draw_pin(){const int j=job.screw,g=1-job.hand;const Task again=todo.front();if(!busy_hand(g)){const V p=head(screws[j]);soon={fingers_to(g,open_hand,.1),reach(g,[this,g,p]{return back_off({p,hands[g].x.q},g,.09);})};}
  soon.push_back(wait(5));soon.push_back(now([this,j]{bench::treat(world,bench_,j,-1,0);screws[j].anew=true;screws[j].version=touch();return 1;}));if(!busy_hand(g))soon.push_back(fingers_to(g,soft_hand,.1));soon.push_back(again);}
 // Does the wheel of this group stand on the floor? What is left of it in the air turns freely.
 double lowest(int i)const{const Part& p=parts[i];double y=9;if(p.s.known()&&p.where==fitted)for(V q:p.s.skin)y=std::min(y,(group(p.group)*p.seat).at(q).y);return y;}
 bool stands_on(int g)const{for(int i=0;i<int(parts.size());i++)if(parts[i].group==g&&lowest(i)<.03)return true;return false;}
 // How far the screw went since the pull began, and how much of that it went lightly: what the arm feels before the wrench clicks.
 double went=0,easy=0,drawn=-9;int went_way=0;bool clicked=false;void went_from(int way_){went=easy=0;went_way=way_;clicked=false;}
 // Turns tool and screw by up to `by` rad of the handle, right-handed about the outward axis: positive loosens. Returns a Note when something happens.
 int effort(double by,double dt){
  Screw& s=screws[job.screw];const int way_=by>0?-1:1;                // of the screw: 1 on
  const double need=phys::resists(*s.t,way_),can=strength();Tool* k=job.tool<0?nullptr:&tools[job.tool];int out_=none;
  const int g=parts[s.of].group;
  // In the air the wheel turns with the tool, unless the other hand holds against it: so far from the axle, so firm.
  double firm=4;if(g>0&&!job.both)if(const Thing o=hands[1-job.hand].holds;o.kind==part&&attached(o.i)&&parts[o.i].group==g){V d=hands[1-job.hand].x.x-group(g).at(wheel[g-1]);d.x=0;firm+=is.one_hand*norm(d);}
  if(g>0&&need>firm&&!(k&&k->impact)&&!stands_on(g)){spin[g-1]+=(outward(s).x>0?1:-1)*by*.6;job.torque=4;for(auto& p:parts)if(p.group==g&&p.where==fitted)p.version=touch();for(int j=0;j<int(screws.size());j++)if(parts[screws[j].of].group==g)screws[j].version=touch();return spins;}
  const bool scale_=way_>0&&k&&k->reads&&k->set>0&&can>=k->set;const double most=scale_?k->set:can;      // a wrench that clicks gives way at its moment
  if(need>=most*(1-1e-9)){job.torque=most;return scale_?clicks:stalls;}
  const double lever=k?(k->axial?.032:k->lever):.02,fastest=(k&&k->impact?25:std::min(k?14.:9.,(k?1.6:.35)/lever))*std::max(.05,hill(need/can));by=std::clamp(by,-fastest*dt,fastest*dt);
  if(way_!=went_way)went_from(way_);
  if(job.first<0)job.first=way_<0?need:0;                  // how hard it was when it broke loose
  const auto o=bench::turn(world,bench_,job.screw,way_*most,std::abs(by)/(2*pi));by=-2*pi*o.turns;
  if(o.why==phys::Stop::reached)out_=scale_?clicks:stalls;
  s.phase+=by;s.version=touch();job.torque=way_>0?phys::resists(*s.t,1):need;went+=std::abs(by);if(job.torque<.1*most)easy=went;s.felt=job.torque;job.angle+=by;
  if(o.met&&s.anew){bench::treat(world,bench_,job.screw,-1,1);s.anew=false;}      // the lock that the manual asks for holds from where the head sits
  if(way_>0&&s.t->clamp<=0)job.drag=std::max(job.drag,job.torque);
  if(o.why==phys::Stop::broke)return broke;if(o.why==phys::Stop::stripped)return slips;
  if(o.flowed&&out_==none&&s.t->good<.9)out_=stretched;
  if(o.why==phys::Stop::out){come_out();return work::out;}
  follow();return out_;}
 void follow(){                                          // tool and hands go with the screw
  const Screw& s=screws[job.screw];
  if(job.tool>=0){Tool& k=tools[job.tool];put_at({tool,job.tool},on_screw(k,s,job.angle,job.lifted));hold_on();}
  else{const V a=outward(s);const Q q=rotation(a,.5*job.angle);const V c=head(s);      // half of it is the hand, the other half rolls between the fingertips
   hands[job.hand].x={c+basis(q)*(finger_home.x-finger_at)+a*job.lifted,normalized(q*finger_home.q)};hands[job.hand].rel=inverse(screw_pose(s))*hands[job.hand].x;}}
 void come_out(){Screw& s=screws[job.screw];s.unsure*=.3;s.at={head(s),rotation(outward(s),s.phase)*frame_yz(outward(s),across(outward(s)))};
  if(job.tool>=0){s.where=BIT;tools[job.tool].screw=job.screw;s.at=tools[job.tool].at*Pose{{0,-.5*head_high(s),0},{}};}else{s.where=HAND;hands[job.hand].holds={screw,job.screw};hands[job.hand].rel=inverse(s.at)*hands[job.hand].x;}
  s.version=touch();job.on=false;
  const int i=s.of;joints++;if(!gripped({part,i})&&attached(i)&&!holder(i)&&!hangs(i))released(i);}
 // Stroke after stroke until `turns` are done (positive: on), the wrench clicks, or it does not go any further.
 void turn_it(double turns){struct S {double left;bool back=false;double stuck=0,since=0;bool begun=false;int by=none;};auto s=std::make_shared<S>();s->left=std::abs(turns)*2*pi;const double way_=turns>0?-1:1;
  todo.push_back([this,s,way_](double dt)->int{
   if(!job.on)return s->begun?1:fail(nothing,{});Tool* k=job.tool<0?nullptr:&tools[job.tool];if(!s->begun&&way_>0&&pinned(job.screw)){draw_pin();return 1;}if(!s->begun){went_from(0);job.drag=0;}s->begun=true;
   const Thing me{screw,job.screw};const bool free_=k&&(k->ratchet||k->impact);
   if(s->back){                                          // the hand goes back for the next stroke
    if(!free_)job.lifted=std::min(.014,job.lifted+.12*dt);const double v=std::min(12.,(k?2.0:.5)/(k&&!k->axial?k->lever:.045))*dt,start=way_>0?job.lo:job.hi;
    if(free_||job.lifted>=.013)job.angle+=std::clamp(start-job.angle,-v,v);if(!free_&&!k)for(int f=0;f<3;f++)for(int b=0;b<3;b++){}follow();
    if(std::abs(start-job.angle)<1e-3){if(!free_){job.lifted-=.24*dt+.12*dt;if(job.lifted>0){follow();return 0;}job.lifted=0;}s->back=false;follow();}return 0;}
   const double room_=way_>0?job.hi-job.angle:job.angle-job.lo;if(room_<1e-4&&!(k&&k->impact)){s->back=true;return 0;}
   const double ask=std::min({way_>0&&!(k&&k->impact)?room_:k&&k->impact?1e9:room_,s->left,25*dt});const double at=screws[job.screw].phase;const int j=job.screw;
   const int r=effort(way_*ask,dt);const double moved=std::abs(screws[j].phase-at);s->left-=moved;
   if(k&&k->impact){job.angle+=std::clamp(job.lo-job.angle,-HAND_TURN*dt,HAND_TURN*dt);if(job.on)follow();}
   if(r==stalls&&light>0){say(ends,me,job.torque);return 1;}
   if(r==stalls||r==spins){s->stuck+=dt;
    if(r==stalls&&k&&!job.both&&!k->axial&&!k->impact&&s->stuck>.4&&!busy_hand(1-job.hand)){s->stuck=0;second_hand();return 1;}
    if(s->stuck<.9)return 0;return fail(r,me,job.torque);}
   s->stuck=0;if(r==clicks||r==work::out||r==broke||r==slips||r==stretched)  {say(r,me,r==work::out?job.first:job.torque);if(r!=stretched)return 1;s->by=r;}
   if(s->left<=1e-4){if(s->by==none){if(way_<0&&job.drag>.3)say(stiff,me,job.drag);else say(done,me,way_>0?job.first:0);}return 1;}
   return 0;});
  if(!soon.empty()){}}
 // The other hand takes hold of the handle beside the first, and the work goes on with the weight of the body.
 void second_hand(){const int g=1-job.hand;const Thing t{tool,job.tool};Task again=todo.front();
  soon={fingers_to(g,open_hand,.1),reach(g,[this,g,t]{const Tool& k=tools[t.i];return on_handle(g,k,k.at,std::min(.11,.45*k.lever));}),fingers_to(g,[this,g,t]{return fingers_on(hands[g].x,g,t);},.18),now([this,g,t]{attach(g,t);job.both=true;return 1;}),again};}
 void tool_off(){todo.push_back([this](double)->int{if(!job.on)return 1;job.on=false;const int g=1-job.hand;const int i=job.tool;
   if(i<0){const int h=job.hand;const Thing t=hands[h].holds;soon={fingers_to(h,open_hand,.12),now([this,h,t]{hands[h].holds={};(void)t;return 1;}),reach(h,[this,h]{return back_off(hands[h].x,h,.09);})};return 1;}
   if(job.both&&hands[g].holds==Thing{tool,i}){soon.push_back(fingers_to(g,open_hand,.12));soon.push_back(now([this,g]{hands[g].holds={};return 1;}));soon.push_back(reach(g,[this,g]{return back_off(hands[g].x,g,.10);}));soon.push_back(fingers_to(g,soft_hand,.1));}
   soon.push_back(bring({tool,i},[this,i]{Pose p=tools[i].at;p.x+=p.turn({0,1,0})*.07;return p;}));soon.push_back(now([this]{say(done);return 1;}));return 1;});}

 // ---------- the lift, looking, touching ----------
 double lowest()const{double y=9;for(const auto& p:parts)if(p.where==fitted&&p.s.known())for(V q:p.s.skin)y=std::min(y,(group(p.group)*p.seat).at(q).y-lift);return y;}
 void raise(double to){auto s=std::make_shared<double>(-1);todo.push_back([this,to,s](double dt)->int{
   int h=-1;for(int k=0;k<2;k++)if(hands[k].holds.kind==control)h=k;if(h<0)return fail(empty,{control,0});
   if(*s<0){*s=std::max(-lowest(),0.);const double was_=lift;lift=0;for(int g=1;g<5;g++)if(!stands_on(g))*s=std::max(*s,.12);lift=was_;}      // without a wheel the car stays on the arms of the lift
  const double end=std::clamp(to,*s,most_lift),d=end-lift;
   if(d<0){const V me{body.x,0,body.z};if(std::abs(me.x)<1.0&&std::abs(me.z)<2.3)return fail(under,{});
    for(int i=0;i<int(parts.size());i++)if(parts[i].where==lying){const V c=parts[i].at.at(parts[i].s.middle);if(std::abs(c.x)<.95&&std::abs(c.z)<2.3&&lift<c.y+.4)return fail(under,{part,i});}}
   lift+=std::clamp(d,-.055*dt,.055*dt);if(std::abs(end-lift)<1e-5){lift=end;say(done,{},lift);return 1;}return 0;});}
 void go(V at,bool look,int skip,bool eyes){todo.push_back([this,at,look,skip,eyes](double)->int{Body b;std::vector<Reach> l={{at,-1}};
   if(look){// from half a metre, eyes on it: on a large part at the place that is nearest
    if(skip>=0&&whole(skip).far>.35){double least=1e9;V near{};for(V q:parts[skip].s.skin){const V p=pose_of(skip).at(q);const double d=norm(p-eye(body))+2*std::max(0.,.25-p.y);if(d<least){least=d;near=p;}}if(least<1e8)l[0].p=near;}
    sought.clear();if(eyes){if(skip>=0){const Pose o=pose_of(skip);for(V q:parts[skip].s.skin)if(const V p=o.at(q);norm(p-l[0].p)<.6)sought.push_back(p);const std::size_t n=sought.size()/14+1;std::vector<V> few;for(std::size_t k=0;k<sought.size();k+=n)few.push_back(sought[k]);sought=few;}if(sought.empty())sought={l[0].p};}
    const bool ok=stand(l,b,skip);sought.clear();if(!ok)return fail(far,{});}
   else{const auto m=floor_map(.20,true,false);b=body;b.lie=0;b.x=at.x;b.z=at.z;if(m[cell(at.x,at.z)]==2)return fail(blocked,{});if(std::hypot(at.x-body.x,at.z-body.z)>.05)b.yaw=std::atan2(at.x-body.x,at.z-body.z);b.high=(1.42-.72*at.y)*is.k;b.lean=.05+.1*at.y;}      // at.y: how far down in the knees, 0 to 1
   soon={walk(b),wait(look?1.2:.05),now([this]{say(done);return 1;})};return 1;});}
 // Push and pull at a part with the hands on it, to feel play.
 void shake(int i,double play){                         // who has it in no hand yet takes hold, shakes and lets go
  if(!gripped({part,i})){todo.push_back([this,i,play](double)->int{const Thing t{part,i};const int h=!busy_hand(1)?1:!busy_hand(0)?0:-1;if(h<0)return fail(full,hands[0].holds);
    take(h,t,false,true);todo.push_back([this,i,play](double)->int{shake_held(i,play);todo.push_back(set_down({part,i}));todo.push_back([this,i](double)->int{for(int k=0;k<2;k++)if(hands[k].holds==Thing{part,i})release(k);return 1;});return 1;});return 1;});}
  else shake_held(i,play);}
 void shake_held(int i,double play){todo.push_back([this,i,play](double)->int{const Thing t{part,i};if(!gripped(t))return fail(empty,t);auto s=std::make_shared<double>(0);
   soon={[this,t,play,s,i](double dt)->int{*s+=dt;const double a=std::sin(*s*9)*std::min(1.,3*(2.4-*s));const V d=ahead(body);const V side{d.z,0,-d.x};
     // Hands and arms give a little, also when the part does not.
     for(int h=0;h<2;h++)if(hands[h].holds==t){Pose p=pose(t)*hands[h].rel;p.x+=(d*(h?-1.:1.)*.4+side*.2)*(a*(.003+play));hands[h].x=p;}
     parts[i].version=touch();shaken=i;shaken_by=a*play;if(*s<2.4)return 0;shaken=-1;hold_on();return 1;},now([this,t,play]{say(done,t,play);return 1;})};return 1;});}
 int shaken=-1;double shaken_by=0;
 void hold_at(int h,V at){todo.push_back([this,h,at](double)->int{const Thing t=hands[h].holds;if(!t)return fail(empty,{});std::vector<Reach> l={{at+unit(V{body.x,1.3,body.z}-at)*.10,h}};step_in(l,-1,soon);
   soon.push_back([this,t,at](double)->int{const V d=unit(at-shoulder(body,hands[0].holds==t?0:1));soon={bring(t,[at,d]{return Pose{at,frame_yz(-d,across(d))};}),wait(3.),now([this,t]{say(done,t);return 1;})};return 1;});return 1;});}

 // A free hand goes to a place and moves there: wipes, sets an adjuster, presses, feels.
 void rub(V at,double T,double wide){todo.push_back([this,at,T,wide](double)->int{
   const int h=!busy_hand(0)?0:!busy_hand(1)?1:-1;if(h<0)return fail(full,hands[0].holds);
   std::vector<Reach> l={{at+unit(V{body.x,1.3,body.z}-at)*.09,h}};step_in(l,-1,soon);
   soon.push_back([this,h,at,T,wide](double)->int{double cost;const V from=shoulder(body,h);auto x=std::make_shared<Pose>(on_tip(h,at,at-from,from,-1,&cost,1.2));
     if(hand_hit(*x,h,-1)>.09)return fail(blocked,hand_meets(*x,h));
     auto t=std::make_shared<double>(0);const V u=x->turn({1,0,0}),v=x->turn({0,1,0});
     soon={reach(h,[x]{return *x;}),[this,h,x,t,u,v,T,wide](double dt)->int{*t+=dt;const double a=*t*7,k=wide*std::min({1.,3* *t,3*(T-*t)});hands[h].x.x=x->x+u*(std::sin(a)*k)+v*(std::sin(a*1.31+1)*k);return *t>=T;},
       reach(h,[this,h]{return back_off(hands[h].x,h,.12);}),fingers_to(h,soft_hand,.15),now([this]{say(done);return 1;})};return 1;});
   return 1;});}

 // ---------- falling ----------
 // One step of part i on its way down; `hit`: how hard it landed, m/s.
 void sink(int i,Part& p,double h,double& hit)const{const Whole& a=whole(i);if(a.skin.empty()){p.falls=false;return;}
   const V half_=(a.hi-a.lo)*.5;const M in_=diag(V{half_.y*half_.y+half_.z*half_.z,half_.x*half_.x+half_.z*half_.z,half_.x*half_.x+half_.y*half_.y}*(a.mass/3)+V{1,1,1}*(a.mass*1e-5));
   phys::Body b;b.set_mass(a.mass,in_);b.q=p.at.q;b.R=basis(b.q);b.p=p.at.at(a.middle);b.v=p.v;b.update_inverse();b.w=p.w;b.L=b.R*(in_*(transpose(b.R)*p.w));
   const int n=8;const double d=h/n;const std::size_t step=std::max<std::size_t>(1,a.skin.size()/160);
   thread_local std::vector<Box> under;under.clear();double top_=0;for(const auto& q:room){const double w=a.far+.05+(std::abs(b.v.x)+std::abs(b.v.z)+a.far*norm(b.w)+5)*h;if(q.lo.x<b.p.x+w&&q.hi.x>b.p.x-w&&q.lo.z<b.p.z+w&&q.hi.z>b.p.z-w){under.push_back(q);top_=std::max(top_,q.hi.y);}}
   const auto ground=[&](double x,double z,double below){double y=0;for(const auto& q:under)if(x>q.lo.x&&x<q.hi.x&&z>q.lo.z&&z<q.hi.z&&q.hi.y<=below)y=std::max(y,q.hi.y);return y;};
   for(int k=0;k<n;k++){b.v.y-=9.81*d;double deep=0;
    // The deepest points on the ground take a blow each, one after the other.
    for(int turn_=0;turn_<4;turn_++){double low=1e-4;V at{};double y0=0;for(std::size_t q=0;q<a.skin.size();q+=step){const V x=b.point(a.skin[q]-a.middle);if(top_-x.y<=-1e-4)continue;const double g=ground(x.x,x.z,b.p.y+.05);const double e=g-x.y;if(e<=-1e-4)continue;const V r=x-b.p;const double vy=b.velocity(r).y;if(e-vy*.01>low){low=e-vy*.01;at=r;y0=e;}}
     if(low<=1e-4)break;deep=std::max(deep,y0);const V u=b.velocity(at);if(u.y>0)continue;const V c=cross(b.inv_world*cross(at,{0,1,0}),at);const double j=-u.y*(u.y<-.5?1.2:1)/(b.im+c.y);hit=std::max(hit,-u.y);
     V slip{u.x,0,u.z};const double sl=norm(slip);b.at({0,j,0},at);if(sl>1e-6){const V t=slip/sl;const V e=cross(b.inv_world*cross(at,t),at);const double f=std::min(.45*j,sl/(b.im+dot(e,t)));b.at(t*-f,at);}}
    b.L=b.L*(1-1.5*d);b.w=b.inv_world*b.L;b.advance(d);if(deep>0)b.p.y+=deep*.4;}
   p.v=b.v;p.w=b.w;p.at={b.p-basis(b.q)*a.middle,b.q};
   p.quiet=norm(p.v)<.12&&norm(p.w)<.5?p.quiet+h:0;if(p.quiet>.25){p.falls=false;p.v=p.w={};}}
 // How a thing comes to lie when it is let down there and nobody pushes it: he lowers it until it does.
 Pose comes_to_lie(int i,const Pose& at)const{return once(2,2,[&]{return falls_to(i,at);});}
 Pose falls_to(int i,const Pose& at)const{Part p=parts[i];p.where=lying;p.root=-1;p.falls=true;p.quiet=0;p.v=p.w={};p.at=at;double hit=0;for(int k=0;k<300&&p.falls;k++)sink(i,p,1./60,hit);return p.at;}
 void fall(double h){
  for(int i=0;i<int(parts.size());i++){Part& p=parts[i];if(!p.falls||p.where!=lying)continue;double hit=0;sink(i,p,h,hit);if(whole(i).skin.empty())continue;put_at({part,i},p.at);if(hit>.7)blow=std::max(blow,hit),blown=i;}
  for(int j=0;j<int(screws.size());j++){Screw& s=screws[j];if(s.where!=DROPPED||s.rests)continue;s.v.y-=9.81*h;s.at.x+=s.v*h;const double g=ground(s.at.x.x,s.at.x.z,s.at.x.y+.05)+head_wide(s);if(s.at.x.y<g){s.at.x.y=g;s.v=s.v.y<-.6?V{s.v.x*.5,-.3*s.v.y,s.v.z*.5}:V{};if(norm(s.v)<.1){s.rests=true;s.at.q=frame_yz({1,0,0},{0,1,0});}}s.version=touch();}
  for(auto& k:tools)if(k.falls){k.at.x.y-=3.*h;const double g=ground(k.at.x.x,k.at.x.z)+.02;if(k.at.x.y<=g){k.at.x.y=g;k.at.q=frame_yz({1,0,0},{0,0,1});k.falls=false;}k.version=touch();}}
 double blow=0;int blown=-1;                               // m/s of the hardest landing since it was asked

 // ---------- a person's own hand ----------
 // What the hand holds follows the person's; metal stops it.
 bool room_for(int i,const Pose& to,double deep)const{const Whole& p=whole(i);const V m=to.at(p.middle);
  for(int k=0;k<int(parts.size());k++){const Part& q=parts[k];if(q.where!=fitted||!q.s.known())continue;const Pose o=pose(q);const V c=o.at(q.s.middle);if(norm(c-m)>p.far+q.s.far)continue;
   for(V x:p.skin){const V y=to.at(x);if(norm(y-c)<q.s.far&&q.s.gap(o.back(y),.01)<deep)return false;}for(V x:q.s.skin){const V y=o.at(x);if(norm(y-m)<p.far&&gap_whole(p,to.back(y),.01)<deep)return false;}}
  return true;}
 void led(double dt){
  light=0;
  if(job.on&&std::abs(lead.twist)>1e-9){Tool* k=job.tool<0?nullptr:&tools[job.tool];const double far_=std::clamp(FULL_PULL/(!k||k->axial?.032:k->lever),.2,1.5),lag=std::clamp(lead.twist,-far_,far_),asked=std::clamp(lag,-.6,.6);double by=asked;lead.twist=0;
   if(clicked&&time-drawn>.6)went_from(0);drawn=time;                    // a new pull
   // An arm is a spring: the further the person draws ahead of the handle, the harder the pull. Who goes slowly feels the screw sit before it breaks.
   const double full=job.both?is.with_weight:is.one_hand;light=k&&!k->impact?std::max(15.,full*std::abs(lag)/far_):0;const bool all_of_it=light<=0||light>=.999*full;const bool ratchet=k&&k->ratchet;
   // A ratchet turns one way: the way of its lever, which the person sets by pushing on.
   if(ratchet&&by*way_set<0){job.angle+=std::clamp(by,-HAND_TURN*dt,HAND_TURN*dt);job.angle=std::max(job.lo,std::min(job.hi,job.angle));follow();return;}
   const double to=job.angle+by;if(!(k&&k->impact)){if(to>job.hi)by=job.hi-job.angle;if(to<job.lo)by=job.lo-job.angle;if(std::abs(by)<1e-6){if(ratchet&&lag*way_set>0){      // the pawl clicks back over the teeth, and he pulls again
       todo.push_front([this,start=lag>0?job.lo:job.hi](double h)->int{job.angle+=std::clamp(start-job.angle,-6*h,6*h);follow();return std::abs(start-job.angle)<1e-3;});}
     else if(!ratchet){// lift, go back, set on again
      soon={[this](double h)->int{job.lifted=std::min(.014,job.lifted+.12*h);follow();return job.lifted>=.0139;},[this,start=by<0||asked<0?job.hi:job.lo](double h)->int{const double v=6*h;job.angle+=std::clamp(start-job.angle,-v,v);follow();return std::abs(start-job.angle)<1e-3;},[this](double h)->int{job.lifted-=.2*h;if(job.lifted<0)job.lifted=0;follow();return job.lifted<=0;}};todo.insert(todo.begin(),soon.begin(),soon.end());soon.clear();}
     return;}}
   const int j=job.screw;const double at=screws[j].phase;const int r=effort(by,dt);clicked=r==clicks;
   if(r==stalls&&!all_of_it){lead.twist=lag*std::exp(-dt/.6);say(done,{screw,j});return;}      // it does not give yet; the arm tires when nobody draws on
   if(r!=none)say(r,{screw,j},r==work::out?0:job.torque);else say(done,{screw,j});
   if(r==none){lead.twist=asked-(screws[j].phase-at);if(lead.twist*asked<0)lead.twist=0;}      // the arm is slower than the wish: the rest follows
   if(r==stalls&&k&&!k->axial&&!k->impact&&!job.both&&!busy_hand(1-job.hand)){todo.push_front(now([]{return 1;}));second_hand();soon.pop_back();todo.insert(todo.begin(),soon.begin(),soon.end());soon.clear();}
   return;}
  if(norm(lead.move)<1e-9)return;V d=lead.move;lead.move={};const double most=1.4*dt;if(norm(d)>most){const V all=d;d=unit(d)*most;lead.move=(all-d)*std::min(1.,.12/norm(all-d));}
  Thing t{};int h=0;for(int k=0;k<2;k++)if(hands[k].holds&&hands[k].holds.kind!=control&&!(job.on&&hands[k].holds==Thing{tool,job.tool})){t=hands[k].holds;h=k;if(t.kind==part)break;}
  if(!t)return;
  if(t.kind==part){Part& p=parts[t.i];Pose at=pose(p);
   if(attached(t.i)){if(const Thing w=holder(t.i)){say(w.kind==screw?held:sits,w);return;}if(whole(t.i).mass*9.81>(hands[0].holds==t&&hands[1].holds==t?is.heft:is.heft*.55)){say(heavy,t,whole(t.i).mass);return;}
    // It gives only where a way is free.
    const Way w=way_out(t.i);if(!is_out(w,t.i)){say(blocked,w.stop<0?Thing{}:Thing{part,w.stop},w.free);return;}guide_dir=w.dir;guide_left=w.clear+.01;guide_at=at;come_off(t.i,carried);guided=t.i;guide_base=target(t.i);}
   if(guided==t.i){const double s=std::clamp(dot(at.x-guide_at.x,guide_dir)+dot(d,guide_dir),0.,guide_left+.02);at.x=guide_at.x+guide_dir*s;if(s>guide_left)guided=-1;
    else if(s<=0){put_at(t,guide_at);settle_on(t.i,guide_base);guided=-1;say(seated,t);return;}}
   else{const Pose to{at.x+d,at.q};if(room_for(t.i,to,-.004))at=to;else{bool ok=false;for(V a:{V{d.x,d.y,0},V{d.x,0,d.z},V{0,d.y,d.z}})if(!ok&&room_for(t.i,{at.x+a,at.q},-.004)){at.x+=a;ok=true;}if(!ok){say(ends,t);
       const int own=p.twin<0?t.i:p.twin,b=attached(own)?-3:target(own);const Pose seat=b==-3||b==t.i?Pose{{99,0,0},{}}:frame_at(b,parts[own].group)*parts[own].seat;if(norm(seat.x-at.x)<.14)fit(t.i);return;}}
    const int own=p.twin<0?t.i:p.twin,b=attached(own)?-3:target(own);const Pose seat=b==-3||b==t.i?Pose{{99,0,0},{}}:frame_at(b,parts[own].group)*parts[own].seat;if(norm(seat.x-at.x)<.10){fit(t.i);return;}}
   if(!make_room(t.i,pose(p),at,dt)){say(ends,t);return;}
   put_at(t,at);}
  else{Pose at=pose(t);at.x+=d;put_at(t,at);}
  hold_on();lean_after(h);}
 V guide_dir{};int guide_base=-1;double guide_left=0;Pose guide_at;int guided=-1;double way_set=1;static constexpr double FULL_PULL=.15;               // m: so far ahead of the handle the arm pulls with all it has
 // How deep part i at this place is in the man who holds it: trunk, legs, and the room that his face keeps.
 double in_himself(int i,const Pose& at,const Body& b)const{const Whole& w=whole(i);const V c=chest(b);double v=std::max(0.,.26-gap_whole(w,at.back(eye(b)),.3));for(double d:{0.,-.2,-.4})v=std::max(v,.15-gap_whole(w,at.back(c+V{0,d,0}),.2));for(double y=.25;y<b.high-.2;y+=.25)v=std::max(v,.12-gap_whole(w,at.back({b.x,y,b.z}),.2));return v;}
 // What he draws towards himself does not pass through him: he steps back before it, as fast as he walks. False when he cannot.
 bool make_room(int i,const Pose& was,const Pose& at,double dt){
  if(body.lie>.5)return true;
  const double before=in_himself(i,was,body);double deep=in_himself(i,at,body);if(deep<=0)return true;
  V d=at.x-was.x,off=V{body.x,0,body.z}-at.at(whole(i).middle);d.y=off.y=0;if(dot(d,off)<=0)return true;const V go=unit(d);
  const auto m=floor_map(.20,true,false);Body b=body;const double most=1.6*dt;double gone=0;
  while(deep>0 && gone<most){const double s=std::min(.01,most-gone);const double x=b.x+go.x*s,z=b.z+go.z*s;if(m[cell(x,z)]==2&&m[cell(b.x,b.z)]!=2)break;b.x=x;b.z=z;gone+=s;const double now_=in_himself(i,at,b);deep=now_;}
  if(deep>std::max(before,0.)+.004)return false;
  body.step+=gone;body.x=b.x;body.z=b.z;return true;}
 // The body follows the hands of the person.
 void lean_after(int h){const V e=wrist(hands[h].x)-shoulder(body,h);const double l=norm(e);if(l<is.reach-.06&&l>.2)return;const double s=(l>is.reach-.06?l-(is.reach-.06):l-.2)/l;const V g=e*s;if(body.lie>.5){shift(g);return;}
  struct Low{Work& w;int i;Body was;double deep;~Low(){if(i>=0&&w.in_himself(i,w.pose(Thing{part,i}),w.body)>deep+.004){w.body.high=was.high;w.body.lean=was.lean;}}} low{*this,hands[h].holds.kind==part?hands[h].holds.i:-1,body,0};if(low.i>=0)low.deep=std::max(0.,in_himself(low.i,pose(hands[h].holds),body));      // he does not bend into what he holds
  const auto m=floor_map(.20,true,false);const double x=body.x+g.x,z=body.z+g.z;if(m[cell(x,z)]!=2){body.x=x;body.z=z;body.step+=std::hypot(g.x,g.z);}else body.lean=std::clamp(body.lean+dot(g,ahead(body)),.0,.5);body.high=std::clamp(body.high+g.y,is.crouch,upright(body.lean));}

 // The store. What was ordered comes when the clock of the bay is there: boxes to a free place of the yard, another car (-1) when the hands are free.
 // `passed` is time in which nobody works. The pictures of the work do not count it.
 struct Load {double due;int i;};std::vector<Load> loads;std::vector<std::array<double,5>> yard;double passed=0,tried=-9;bool another=false;
 double clock()const{return time+passed;}
 double to_wait()const{double d=1e18;for(const auto& l:loads)d=std::min(d,l.due-clock());return d;}
 void unload(){
  if(loads.empty() || clock()-tried<1)return;
  tried=clock();
  for(auto l=loads.begin();l!=loads.end();){
   bool in=l->due<=clock()+1e-6;
   if(in && l->i>=0){Pose p;in=false;for(const auto& y:yard)if((in=spot(l->i,{y[0],0,y[1]},{y[2],0,y[3]},y[4],p)))break;      // no room: the van waits
    if(in){auto& x=parts[l->i];x.at=p;x.where=lying;x.root=-1;x.falls=false;x.version=touch();joints++;}}
   else if(in)another=true;
   if(in)l=loads.erase(l);else ++l;}}
 Task wait_for_load(){return [this](double)->int{const double d=to_wait();if(d<1e17){passed+=std::max(0.,d);tried=-9;unload();say(done);}else say(nothing);return 1;};}
 // An arm moves and a hand turns only so fast. What asks for more takes longer: the rest of it comes in the next moment.
 // A hand on a handle rolls round it and lies as much aslant as the wrist needs it; one that has nothing to do hangs in line with its arm.
 // Where a palm has moved on the thing that it holds, the fingers close again as they lie now.
 Pose closed_at[2];Thing closed_on[2];
 // The four fingers follow at once and the thumb closes where it was; it looks for a better place when the palm lies still.
 bool thumb_late[2]={false,false};Pose still_at[2];
 bool thumb_lies(const Grip& g,int h,Thing t)const{V p[4];bones(0,g.bend[0],g.across,g.spread,p);const Pose o=pose(t);const double r=fingers()[0].r;double pad=9;for(int j=0;j<3;j++)for(double u:{.35,.7,1.}){const double d=off_it(t,o.back(hands[h].x.at(hand_point(h,p[j]+(p[j+1]-p[j])*u))))-r;if(d<-.004)return false;if(j==2)pad=std::min(pad,d);}return pad<.003;}
 // Round the same thing in a new way: the thumb closes beside where it was, and only looks for another place when it does not come to lie there.
 Grip hold_again(int h,Thing t)const{const Grip g=fingers_on(hands[h].x,h,t,hands[h].grip.across);return t.kind==tool||thumb_lies(g,h,t)?g:fingers_on(hands[h].x,h,t);}
 void close_again(){for(int h=0;h<2;h++){const Thing t=hands[h].holds;if(t.kind!=part){closed_on[h]={};continue;}const Pose r=hands[h].rel;Grip& g=hands[h].grip;
  if(!(closed_on[h]==t)){closed_on[h]=t;closed_at[h]=still_at[h]=r;thumb_late[h]=false;continue;}
  const bool rests=turn_between(still_at[h].q,r.q)<1e-3&&norm(still_at[h].x-r.x)<1e-4;still_at[h]=r;
  if(turn_between(closed_at[h].q,r.q)>=.1||norm(closed_at[h].x-r.x)>=.005){closed_at[h]=r;Grip f=fingers_on(hands[h].x,h,t,g.across);g=f;thumb_late[h]=true;}
  else if(thumb_late[h]&&rests){if(!thumb_lies(g,h,t))g=fingers_on(hands[h].x,h,t);thumb_late[h]=false;}}}
 double idle[2]={0,0};                                  // s that a hand has had nothing to do: one that is about to close stays where it is
 // Whether the closed fingers have room when the palm turns by u: looked at some way ahead, and not again at once where they have none.
 struct Palm {double spare[2]={0,0},wait[2]={0,0};Pose at;} palm[2];
 bool roomy(const Pose& x,int h,int i,double u,double by){Palm& p=palm[h];const int k=u<0;if(p.spare[k]>=by)return true;if(p.wait[k]>0)return false;auto free_=[&](double a){return finger_depth(Pose{x.x,normalized(rotation(x.turn({0,0,1}),k?-a:a)*x.q)},h,i)<.0015;};
  for(double a:{.12,.04})if(a>=by&&free_(a)){p.spare[k]=a;return true;}p.wait[k]=6;return false;}
 void ease_wrists(double dt,const Pose (&was)[2]){
  for(int h=0;h<2;h++){const Thing t=hands[h].holds;Pose& x=hands[h].x;idle[h]=t||norm(x.x-was[h].x)>1e-9?0:idle[h]+dt;
   if(const double q=turn_between(was[h].q,x.q),most=1.2*HAND_TURN*dt;q>most&&!job.on&&!anchored(h)&&!(t&&hands[1-h].holds==t)){const V w=wrist(x);x.q=part_way(was[h].q,x.q,most/q);x.x=w+x.turn({0,WRIST,0});if(t)put_at(t,x*inverse(hands[h].rel));}
   double least=strained(x,h,swing[h]);if(least<.5)continue;
   if(!t){if(idle[h]<.4&&!todo.empty())continue;if(norm(x.x-was[h].x)>1e-9&&!todo.empty()&&held_from.count(-1-h)==0)continue;const V w=wrist(x),d=unit(w-elbow(w,shoulder(body,h),h,swing[h])),y=x.turn({0,1,0}),n=cross(y,d);if(norm(n)<1e-6)continue;
    const Q q=rotation(unit(n),std::min(3*dt,turn_to(y,d)));x.q=normalized(q*x.q);x.x=w+x.turn({0,WRIST,0});continue;}
   if(t.kind==screw&&job.on&&job.tool<0&&job.hand==h){    // fingertips on a head: the hand leans round it
    const Pose home=finger_home;const V c=finger_at;for(int n=0;n<6;n++){const V about=n<2?V{1,0,0}:n<4?V{0,1,0}:V{0,0,1};const Q q=rotation(about,n%2?-2.5*dt:2.5*dt);const Pose p{c+basis(q)*(x.x-c),normalized(q*x.q)};if(strained(p,h,swing[h])>=least-1e-6||hand_hit(p,h,-1)>hand_hit(x,h,-1)+.002)continue;
      const Pose to{c+basis(q)*(home.x-c),normalized(q*home.q)};if(turn_between(to.q,finger_first)>.6)continue;least=strained(p,h,swing[h]);finger_home=to;}
    if(turn_between(home.q,finger_home.q)>1e-9)follow();continue;}
   if(t.kind==part){                                     // flat on a thing it turns on its palm
    const double by=2*dt,had=hand_hit(x,h,t.i);auto touch=[&](const Pose& p){double d=9;for(double b:{-.03,0.,.03})for(double a:{-.028,0.,.028})d=std::min(d,gap_whole(whole(t.i),pose(t).back(p.at({a,b,0})),.08));return d;};
    const double d0=touch(x);if(d0>PALM+.02)continue;Pose best=x;
    if(turn_between(palm[h].at.q,hands[h].rel.q)>.01||norm(palm[h].at.x-hands[h].rel.x)>.002){palm[h]={};palm[h].at=hands[h].rel;}for(double& w:palm[h].wait)w-=dt;if(palm[h].wait[0]>0&&palm[h].wait[1]>0)continue;
    for(double u:{by,-by}){const Q q=rotation(x.turn({0,0,1}),u);const Pose p{x.x,normalized(q*x.q)};const double v=strained(p,h,swing[h]);if(v<least-1e-6&&hand_hit(p,h,t.i)<=had+.002&&touch(p)>d0-.001&&roomy(x,h,t.i,u,by)){least=v;best=p;}}      // the closed fingers have to have room as well
    if(const double q=turn_between(best.q,x.q);q>1e-9){const int k=dot(best.turn({0,1,0}),x.turn({1,0,0}))>0;palm[h].spare[k]-=by;palm[h].spare[1-k]+=by;palm[h].wait[1-k]=0;}
    x=best;hands[h].rel=palm[h].at=inverse(pose(t))*x;continue;}
   if(t.kind!=tool)continue;const Tool& k=tools[t.i];const V a=k.at.turn(k.axial?V{0,1,0}:V{0,0,1}),c=x.at(grasp::bar_spot(k.bar));const double by=4*dt;Pose best=x;
   for(int n=0;n<4;n++){const V about=n<2?a:x.turn({0,0,1});const Q q=rotation(about,n%2?-by:by);const Pose p{c+basis(q)*(x.x-c),normalized(q*x.q)};if(n>1&&std::abs(dot(p.turn({1,0,0}),a))<.88)continue;if(k.impact&&dot(p.turn({0,.86,.51}),k.at.turn({0,-1,0}))<std::min(.9,dot(x.turn({0,.86,.51}),k.at.turn({0,-1,0}))))continue;
    const double v=strained(p,h,swing[h]);if(v<least-1e-6&&hand_hit(p,h,-1)<=hand_hit(x,h,-1)+.002){least=v;best=p;}}
   x=best;hands[h].rel=inverse(k.at)*x;}}
 static double turn_to(V a,V b){return std::acos(std::clamp(dot(a,b),-1.,1.));}
 static constexpr double ARM_SPEED=2.4,HAND_TURN=9.;     // m/s with the walk, rad/s (estimates)
 bool quick=false;
 void at_pace(double dt){const Pose was[2]={hands[0].x,hands[1].x};const int n=quick?8:job.on?4:1;double u=0;
  for(int k=0;k<n&&!todo.empty()&&u<.9;k++){Task t=todo.front();const int r=t(dt/n);if(r==1){if(!todo.empty())todo.pop_front();if(!soon.empty()){todo.insert(todo.begin(),soon.begin(),soon.end());soon.clear();}}
   hold_on();arms();for(int h=0;h<2;h++)u=std::max({u,norm(hands[h].x.x-was[h].x)/(ARM_SPEED*dt),turn_between(was[h].q,hands[h].x.q)/(HAND_TURN*dt)});}
  quick=u>.4;}
 void step(double dt){if(time-share_at>1/30.-1e-6||time<share_at){share_at=time;spent=0;}
  const Pose was[2]={hands[0].x,hands[1].x};time+=dt;unload();if(!todo.empty())at_pace(dt);else led(dt);
  board_along();hold_on();arms();ease_wrists(dt,was);close_again();elbows(dt);his_turn(dt);fall(dt);look_about(dt);look_on();}
 // An arm is as long as it is: a free hand comes along with the shoulder, with what it carries; a hand that holds on to something fixed draws the body after it.
 double swing[2]{},swing_to[2]{};int swung=0;
 double covers(V w,V e,V s,const std::vector<std::pair<V,double>>& l,V look)const{Scene o;o.arms={{w,e,.045},{e,s,.055}};return unseen(o,l,look);}
 // The elbows go where the least metal is, not faster than an arm does. An arm that is before the work swings out of the way of the eyes.
 void elbows(double dt){if(swung++%6==0){const auto work_=dim>.2?goals(minded):std::vector<std::pair<V,double>>{};double all=1e-9;for(const auto& g:work_)all+=g.second;const V look=eyes();for(int h=0;h<2;h++){const V w=wrist(hands[h].x),s=shoulder(body,h);const Thing t=hands[h].holds;const int skip=t.kind==part?t.i:-1;double least=1e9;
    for(double a:{0.,.35,.7,-.3,-.6,1.,1.3,1.6,1.9}){const double v=bones_hit(s,w,h,a,skip,least)+.012*std::abs(a)+.006*std::abs(a-swing_to[h])+.02*strained(hands[h].x,h,a)+(work_.empty()?0:covers(w,elbow(w,s,h,a),s,work_,look)*.04/all);if(v<least-1e-9){least=v;swing_to[h]=a;}if(a==0&&v<.02+.006*std::abs(swing_to[h]))break;}}}
  for(int h=0;h<2;h++)swing[h]+=std::clamp(swing_to[h]-swing[h],-2.5*dt,2.5*dt);}
 void arms(){
  for(int h=0;h<2;h++){
   if(!hands[h].holds&&!anchored(h)){double low=0;for(V p:{V{.036,.035,0},V{-.036,.035,0},V{.036,-.035,0},V{-.036,-.035,0},V{0,.075,.022}})low=std::min(low,hands[h].x.at(hand_point(h,p)).y-.014);hands[h].x.x.y-=low;}      // the floor is solid
   const V e=wrist(hands[h].x)-shoulder(body,h);const double l=norm(e);if(l<=is.reach)continue;const V g=e*((l-is.reach)/l);const Thing t=hands[h].holds;
   const bool fixed=anchored(h)||(job.on&&(job.tool<0?job.hand==h:t==Thing{tool,job.tool}));
   if(!fixed){if(t){Pose at=pose(t);at.x=at.x-g;put_at(t,at);for(auto& k:hands)if(k.holds==t)k.x=at*k.rel;}else hands[h].x.x=hands[h].x.x-g;continue;}
   shift(g);}
 }
#include "two.hpp"
};
V v3(const double* p){return {p[0],p[1],p[2]};}
Pose p7(const double* p){return {v3(p),normalized({p[3],p[4],p[5],p[6]})};}
void out7(const Pose& p,double* o){o[0]=p.x.x;o[1]=p.x.y;o[2]=p.x.z;o[3]=p.q.w;o[4]=p.q.x;o[5]=p.q.y;o[6]=p.q.z;}
Shape shape(const double* forms,int n,const double* points,int m,int most){
 Shape s;for(int i=0;i<n;i++,forms+=19){Form f;f.kind=int(forms[0]);f.at=v3(forms+1);f.R={v3(forms+4),v3(forms+7),v3(forms+10)};f.h=v3(forms+13);f.inner=forms[16];f.sector=forms[17];f.hole=forms[18];s.forms.push_back(f);}
 if(m){std::vector<V> p;for(int i=0;i<m;i++)p.push_back(v3(points+3*i));s.cloud.emplace_back();s.cloud.back().build(std::move(p));}
 s.ready(most);return s;}
} // namespace work
using work::Work;
#define EXPORT extern "C" __attribute__((visibility("default")))
EXPORT Work* work_new(const double wheels[12]){auto* w=new Work;for(int i=0;i<4;i++)w->wheel[i]=work::v3(wheels+3*i);for(int h=0;h<2;h++){w->hands[h].x=w->frame(w->body)*w->rest(h);w->hands[h].grip=Work::soft_hand();}return w;}
EXPORT void work_free(Work* w){delete w;}
// row: mass, seat pose, explode, group (0, or 1..4 with a wheel), carrier or -1
EXPORT int work_part(Work* w,const double row[13],const double* forms,int n,const double* points,int m){work::Part p;p.mass=row[0];p.seat=work::p7(row+1);p.explode=work::v3(row+8);p.group=int(row[11]);p.s=work::shape(forms,n,points,m,420);w->parts.push_back(std::move(p));return int(w->parts.size())-1;}
EXPORT void work_need(Work* w,int i,int on){w->parts[i].needs.push_back(on);w->parts[on].users.push_back(i);}
// row: pos, axis, head, size, length, pitch, diameter (mm). Its number is that of the catalogue, which the engine has too.
EXPORT int work_screw(Work* w,int of,int onto,const double r[11]){work::Screw s;s.of=of;s.onto=onto;s.pos=work::v3(r);s.axis=phys::unit(work::v3(r+3));s.head=int(r[6]);s.size=r[7];s.length=r[8];s.pitch=r[9];s.diameter=r[10];w->screws.push_back(s);w->parts[of].screws.push_back(int(w->screws.size())-1);return int(w->screws.size())-1;}
// row: lever, most, bar, neck, ratchet, reads, axial, impact, bits, gauge, heads, home pose, mass, three extensions (0: none), the least on its scale
EXPORT int work_tool(Work* w,const double r[23],const double* forms,int n){work::Tool t;t.lever=r[0];t.most=r[1];t.bar=r[2];t.neck=r[3];t.ratchet=r[4]>0;t.reads=r[5]>0;t.axial=r[6]>0;t.impact=r[7]>0;t.bits=r[8]>0;t.gauge=r[9]>0;t.heads=int(r[10]);t.mass=r[18];t.longer={0};for(int i=19;i<22;i++)if(r[i]>0)t.longer.push_back(r[i]);t.home=t.at=work::p7(r+11);t.least=r[22];t.s=work::shape(forms,n,nullptr,0,300);w->tools.push_back(std::move(t));return int(w->tools.size())-1;}
EXPORT void work_box(Work* w,const double b[6]){w->room.push_back({work::v3(b),work::v3(b+3)});}
// where: 0 fitted, 1 lying at pose, 3 away
EXPORT void work_set_part(Work* w,int i,int where,const double* pose){auto& p=w->parts[i];p.where=work::Where(where&15);p.root=where>>4;p.root=where==work::fitted||(where&15)!=work::riding?-1:+p.root;if(pose)p.at=work::p7(pose);p.falls=false;p.version=w->touch();w->joints++;}
// The screws of car `car` in this world are the ones that the hands turn. Called again when the car was given anew.
EXPORT int work_bind(Work* w,World* world,int car){if(bench::screws(world,car)<int(w->screws.size()))return -1;w->world=world;w->bench_=car;for(int j=0;j<int(w->screws.size());j++)w->screws[j].t=bench::screw(world,car,j);w->watch();return 0;}
EXPORT void work_lay_screw(Work* w,int j,int where){auto& k=w->screws[j];{k.where=work::Place(where);if(where==work::TRAY)k.at={{w->tray_at.x+(j%34+.5)*.032,w->tray_at.y+.004,w->tray_at.z+(j/34+.5)*.032},grasp::frame_yz({1,0,0},{0,1,0})};}k.version=w->touch();}
EXPORT void work_lift(Work* w,double h){w->lift=h;}
EXPORT int work_busy(const Work* w){return !w->todo.empty();}
EXPORT void work_stop(Work* w){w->todo.clear();w->soon.clear();w->lead={};}
// One step for the hands. Returns 0, or -1 for an unknown one. a: see mechanic.py.
EXPORT int work_do(Work* w,int op,int hand,int kind,int i,const double a[8]){
 const work::Thing t{kind,i};w->note=work::none;w->who={};w->value=0;w->kept=-1;w->minded.clear();const bool both=hand==2;hand=hand==1;
 auto off=[&]{if(w->job.on)w->tool_off();};
 switch(op){
  case 0:off();w->go(work::v3(a),a[3]>0,kind==work::part?i:-1,kind!=work::no);break;
  case 1:{off();work::Thing n=t;if(a[1]>0&&w->unpack(i))n.i=w->parts[i].twin;w->take(hand,n,a[0]>0,false,a[2]>0);break;}
  case 2:if(!(w->job.on&&w->job.tool<0))off();if(both&&(w->busy_hand(0)||w->busy_hand(1))){if(w->hands[0].holds==w->hands[1].holds)w->todo.push_back(w->set_down(w->hands[0].holds));for(int h=0;h<2;h++)if(w->busy_hand(h))w->release(h);}else w->release(hand);break;
  case 3:off();w->put(t,work::v3(a),work::v3(a+3),a[6],int(a[7])&1,int(a[7])&2);break;
  case 4:off();w->stow(hand);break;
  case 5:off();w->fetch(hand,i,a[0]>0);break;
  case 6:off();w->pull(i,work::v3(a));break;
  case 7:off();w->fit(i);break;
  case 8:off();w->set_on(hand,i);break;
  case 9:w->light=w->gentle(a[1]);w->turn_it(a[0]);break;
  case 10:off();w->socket(hand,a[0],a[1]);break;
  case 11:w->scale(hand,a[0]);break;
  case 12:w->raise(a[0]);break;
  case 13:off();w->shake(i,a[0]);break;
  case 14:off();w->hold_at(hand,work::v3(a));break;
  case 15:off();break;
  case 18:w->load(hand);break;
  case 16:w->todo.push_back(a[0]<0?w->wait_for_load():w->wait(a[0]));break;
  case 17:off();w->rub(work::v3(a),a[3],a[4]);break;
  default:return -1;}
 return 0;}
// twist and way: above 0 closes the screw, as with `turn`.
EXPORT void work_lead(Work* w,const double move[3],double twist,double way){w->lead.move+=work::v3(move);w->lead.twist-=twist;if(way!=0)w->way_set=-way;}
EXPORT void work_step(Work* w,double dt){for(;dt>1e-9;dt-=1./60)w->step(std::min(dt,1./60));}
// How hand h touches what it holds: gap of the palm, of the five fingers, and the deepest bone in it, m.
// How much of what the hands work on the eyes do not see, 0 to 1; -1 when there is nothing to see.
EXPORT double work_unseen(const Work* w,int arms){const auto l=w->goals(w->minded);if(l.empty())return -1;double all=0;work::V c{};for(const auto& [p,k]:l){all+=k;c+=p*k;}auto o=w->between(c*(1/all),w->eyes(),.35);if(arms)o.arms=w->my_arms(w->body);return w->unseen(o,l,w->eyes())/all;}
// The same for an onlooker at p.
EXPORT double work_unseen_from(const Work* w,const double p[3]){const auto l=w->goals(w->minded);if(l.empty())return -1;double all=0;for(const auto& g:l)all+=g.second;auto o=w->between(w->gaze,work::v3(p),.35);o.arms=w->my_body(w->body);return w->unseen(o,l,work::v3(p))/all;}
// Whether somebody could stand like this (x, z, yaw, high, lean) with the wrist of hand h at p: the strain of the arm in m, what the ground is there (0 free, 1 under something, 2 not),
// the part that back or head would be in, the part that the arm would go through (-1: none).
EXPORT void work_stance(const Work* w,const double b[5],const double p[3],int h,double o[4]){work::Body q;q.x=b[0];q.z=b[1];q.yaw=b[2];q.high=b[3];q.lean=b[4];const auto t=work::v3(p);o[0]=phys::norm(t-w->shoulder(q,h));o[1]=w->floor_map(.08)[work::Work::cell(q.x,q.z)];o[2]=w->inside(q,-1);o[3]=w->barred(q,t,h,-1);}
// How far the wrist is bent now, rad: up or down, and to the side.
EXPORT void work_bent(const Work* w,int h,double o[2]){const auto& x=w->hands[h].x;const auto p=w->wrist(x);const auto s=w->shoulder(w->body,h);const auto d=grasp::transpose(grasp::basis(x.q))*grasp::unit(p-w->elbow(p,s,h,w->swing[h]));o[0]=std::atan2(d.z,d.y);o[1]=std::asin(std::clamp(d.x,-1.,1.));}
EXPORT int work_barred(const Work* w,int h){const auto t=w->hands[h].holds;return w->barred(w->body,w->wrist(w->hands[h].x),h,t.kind==work::part?t.i:-1);}
// How far the middle of forearm and upper arm of hand h is from metal, m (below zero: in it), and in which part.
EXPORT void work_sleeve(const Work* w,int h,double o[4]){const auto s=w->shoulder(w->body,h),a=w->wrist(w->hands[h].x),e=w->elbow(a,s,h,w->swing[h]);const auto t=w->hands[h].holds;const int skip=t.kind==work::part?t.i:-1;for(int k=0;k<2;k++){double d=.1;int who=-1;const auto p=k?e:a,q=k?s:e;for(int i=0;i<=8;i++){int n=-1;const double g=w->metal(p+(q-p)*(i/8.),.1,skip,-1,&n);if(g<d){d=g;who=n;}}o[k]=d;o[2+k]=who;}}
// The same place by place: rows of x, y, z, weight, what is before it (-1 nothing, -2 a tool, -3 an arm, else the part).
EXPORT void work_show(const Work* w,const int* l,int n,double most){w->show(l,n,most);}
EXPORT int work_shows(const Work* w,int i,double most){return w->shows(i,most);}
EXPORT int work_before(const Work* w,double* o){int n=0;for(const auto& [p,k]:w->goals(w->minded)){auto s=w->between(p,w->eyes(),.05);s.arms=w->my_arms(w->body);int who=-1;w->hidden(s,p,w->eyes(),.03,&who);for(double x:{p.x,p.y,p.z,k,double(who)})*o++=x;n++;}return n;}
EXPORT void work_touches(const Work* w,int h,double o[7]){w->touches(h,o);}
// body 6, lift, spin 4, two hands of (pose 7, bends 15, across, spread, kind, index), job: on, tool, screw, torque, angle, note, kind, index, value, time, hardest landing, its part, shaken part, by
// Who works here: height in m, weight in kg.
EXPORT void work_body(Work* w,double tall,double kilos){const double was=w->is.k;w->is=work::Build{std::clamp(tall,1.4,2.1),std::clamp(kilos,40.,140.)};w->body.high*=w->is.k/was;for(int h=0;h<2;h++)if(!w->hands[h].holds)w->hands[h].x=w->frame(w->body)*w->rest(h);}
// Somebody who helps with what is too heavy for one: his height, weight, and where he stands by.
EXPORT void work_second(Work* w,double tall,double kilos,double x,double z,double yaw){work::Body b;b.x=x;b.z=z;b.yaw=yaw;w->second(tall,kilos,b);}
// Him as he is now: body 6, two hands of (pose 7, bends 15, across, spread, kind, index), swing 2, height; 0 when there is nobody.
EXPORT double work_lifts(const Work* w){return w->lifts();}
EXPORT int work_read(Work* w,double* o){int n=0;auto put=[&](double x){o[n++]=x;};const auto& b=w->body;for(double x:{b.x,b.z,b.yaw,b.high,b.lean,b.step,+w->lift})put(x);for(double x:w->spin)put(x);
 for(const auto& h:w->hands){work::out7(h.x,o+n);n+=7;for(const auto& f:h.grip.bend)for(double x:f)put(x);put(h.grip.across);put(h.grip.spread);put(h.holds.kind);put(h.holds.i);}
 for(double x:{double(w->job.on),double(w->job.tool),double(w->job.screw),w->job.torque,w->job.angle,double(w->note),double(w->who.kind),double(w->who.i),w->value,w->time,w->blow,double(w->blown),double(w->shaken),w->shaken_by})put(x);{const work::V e=w->eyes(),g=w->gaze;for(double x:{e.x,e.y,e.z,g.x,g.y,g.z,w->dim,w->view.yaw,w->view.pitch,w->view.dist,w->went,w->easy,w->swing[0],w->swing[1],b.lie,w->board.x,w->board.z,w->board.yaw,w->is.tall,w->is.kilos})put(x);}w->blow=0;w->blown=-1;return n;}
// The one who helps: x, z, yaw, high, lean, step, lie, height in m, gaze 3, the elbows 2, and the two hands as above. Returns 0 when there is nobody.
EXPORT int work_read_second(Work* w,double* o){if(!w->mate)return 0;const auto& p=*w->mate;const auto& b=p.body;int n=0;auto put=[&](double x){o[n++]=x;};for(double x:{b.x,b.z,b.yaw,b.high,b.lean,b.step,b.lie,p.is.tall,p.gaze.x,p.gaze.y,p.gaze.z,p.swing[0],p.swing[1]})put(x);
 for(const auto& h:p.hands){work::out7(h.x,o+n);n+=7;for(const auto& f:h.grip.bend)for(double x:f)put(x);put(h.grip.across);put(h.grip.spread);put(h.holds.kind);put(h.holds.i);}return n;}
// What changed after `since`: rows of kind, index, where, pose 7, turns, clamp, good (tool: size, ext, set). Returns the rows; the mark of now in out[-1] of the caller's `mark`.
EXPORT int work_changed(Work* w,int since,int* mark,double* o,int most){int n=0;w->watch();auto row=[&](int k,int i,int where,const grasp::Pose& p,double a,double b,double c){if(n>=most)return;double* r=o+13*n++;r[0]=k;r[1]=i;r[2]=where;work::out7(p,r+3);r[10]=a;r[11]=b;r[12]=c;};
 for(int i=0;i<int(w->tools.size());i++){const auto& t=w->tools[i];if(t.version>since)row(1,i,t.carried,t.at,t.size,t.ext,t.set);}
 for(int i=0;i<int(w->parts.size());i++){const auto& p=w->parts[i];if(p.version>since)row(2,i,p.where,w->pose(p),p.root,0,p.falls);}
 for(int i=0;i<int(w->screws.size());i++){const auto& s=w->screws[i];if(s.version>since)row(3,i,s.where,w->screw_pose(s),s.t->turns,s.t->clamp,s.t->good);}
 *mark=w->count;return n;}
// For tests and for planning: the way a part comes off. out: direction, free, clear, part in the way. Returns 1 when it is free.
// One way for one part: along d[0..2] after it has moved by d[3..5]; free, clear and who stops it.
EXPORT double work_shown(const Work* w,int i){return w->shown(i);}
EXPORT void work_along(const Work* w,int i,const double d[6],double o[3]){const auto x=w->way(i,phys::unit(phys::V{d[0],d[1],d[2]}),w->going(i),phys::V{d[3],d[4],d[5]});o[0]=x.free;o[1]=x.clear;o[2]=x.stop;}
EXPORT int work_way(const Work* w,int i,double o[6]){const auto x=w->way_out(i);o[0]=x.dir.x;o[1]=x.dir.y;o[2]=x.dir.z;o[3]=x.free;o[4]=x.clear;o[5]=x.stop;return w->is_out(x,i);}
EXPORT int work_room(const Work* w,int tool,int j,double ext,double o[3]){const auto s=w->sweep(w->tools[tool],w->screws[j],ext);o[0]=s.lo;o[1]=s.hi;o[2]=s.stop;return s.score>=0;}
// A free place for a part on a surface: lo x, lo z, hi x, hi z, height.
EXPORT int work_spot(const Work* w,int i,const double a[5],double o[7]){grasp::Pose p;if(!w->spot(i,{a[0],0,a[1]},{a[2],0,a[3]},a[4],p))return 0;work::out7(p,o);return 1;}
// Where boxes are put down, what is on its way (i: a part in its box, -1 another car), and how things stand: s passed, whether the car has come, then (i, s left).
EXPORT void work_yard(Work* w,const double a[5]){w->yard.push_back({a[0],a[1],a[2],a[3],a[4]});}
EXPORT void work_order(Work* w,int i,double left){w->loads.push_back({w->clock()+left,i});w->tried=-9;}
EXPORT int work_store(const Work* w,double* o,int most){o[0]=w->passed;o[1]=w->another;int n=0;for(const auto& l:w->loads){if(n>=most)break;o[2+2*n]=l.i;o[3+2*n]=std::max(0.,l.due-w->clock());n++;}return n;}
EXPORT void work_twin(Work* w,int i,int of){auto& p=w->parts[i];p.twin=of;p.group=0;p.where=work::away;}
// Whether part i lies in its place without screws and hands, as one sees and feels it: 0 when it would come down.
EXPORT int work_rests(const Work* w,int i){return w->rests(i);}
// Whether this body, with its helper when there is one, can hold fitted part i, with all that sits on it, in its place while it starts the first screw: it lies there by itself, or one hand is enough. o: its weight in kg.
EXPORT int work_manages(const Work* w,int i,double* o){const double m=w->whole(i).mass;*o=m;return m*9.81<=.55*w->is.heft+(w->mate?w->mate->is.heft:0)||work_rests(w,i);}
// The way of part i, carried by two at height y, from one place to another (x, z, yaw of the line between them): how many corners it has, -1 for none; its length, the places looked at.
EXPORT int work_pair_way(const Work* w,int i,double y,const double from[3],const double to[3],double aside,double out[3*32],double stats[2]){const auto& p=w->whole(i);const auto e=p.hi-p.lo;const double a=.5*std::max(e.x,e.z),b=.5*std::min(e.x,e.z);const auto feet=w->draw_floor(.2,true,true,i);const auto air=w->air_map(y-.5*e.y,y+.5*e.y,i);
 const double r=aside?.7*a:a+pair_::ROOM,s=aside?std::copysign(b+pair_::ROOM,aside):0;const pair_::Floor f{feet,air,a,b,{{r,s},{-r,s}}};pair_::Place s0{from[0],from[1],from[2]},s1{to[0],to[1],to[2]};if(!f.settle(s0,.8))return -2;if(!f.settle(s1,.8))return -3;const auto l=f.way(s0,s1);stats[0]=0;stats[1]=f.looked;double x=from[0],z=from[1];int n=0;for(const auto& q:l){stats[0]+=std::hypot(q.x-x,q.z-z);x=q.x;z=q.z;if(n<32){out[3*n]=q.x;out[3*n+1]=q.z;out[3*n+2]=q.yaw;}n++;}return l.empty()?-1:n;}
EXPORT void work_maps(const Work* w,double lo,double hi,int i,unsigned char* a,unsigned char* b){const auto f=w->draw_floor(.2,true,true,i);const auto m=w->air_map(lo,hi,i);std::copy(f.begin(),f.end(),a);std::copy(m.begin(),m.end(),b);}      // for looking at them
EXPORT double work_takes(const Work* w,int i,int on){return w->takes(i,on>0);}
// How high the lowest point of a fitted part is above the floor when the car stands on it.
EXPORT double work_low(const Work* w,int i){return w->lowest(i)-w->lift;}
EXPORT int work_broad(const Work* w,int i){return w->mate&&w->too_broad(i);}      // his arms end before it lies: it takes two to lay it down
EXPORT void work_share(Work* w,int n){w->share=n;}
EXPORT int work_takes_two(const Work* w,int i){return w->mate&&w->whole(i).mass<=w->lifts()&&(w->too_much(i)||w->too_broad(i));}      // too much for one body, and the two of them can carry it
// Which part he has just been called for, -1 none, and why: 1 too heavy for one, 2 too heavy for the one hand that is free, 3 too broad, 4 it has to be turned over. Asked once.
EXPORT int work_called(Work* w,int* why){const int i=w->called;*why=w->call_why;w->called=-1;return i;}
EXPORT int work_dragged(const Work* w){return w->job.drag>.3;}      // the last screw turned hard before its head was down
EXPORT int work_swapped(Work* w){const int i=w->swapped;w->swapped=-1;return i;}
EXPORT double work_gap(const Work* w,int i,const double p[3]){return w->parts[i].s.gap(w->pose(w->parts[i]).back(work::v3(p)));}
EXPORT double work_metal(const Work* w,const double p[3],int skip){return w->metal(work::v3(p),.5,skip);}
#undef EXPORT
#pragma GCC diagnostic pop
