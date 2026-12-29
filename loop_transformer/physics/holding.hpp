#pragma once
#include <array>
#include <functional>
#include <cstring>
#include <memory>
#include <mutex>
#include <vector>
#include "fastening.hpp"
#include "surface.hpp"
#include "blocks.hpp"
#include "crew.hpp"
// Many rigid pieces held to each other by screws, ties and touching shapes, all on a few moving bases. One law for every piece.
//
// A piece is either tight or loose. A tight one follows what it is screwed to; the forces to do that go through the graph of pieces from the outermost to
// the bases and split over the screws by stiffness (rest). A loose one has its own motion, solved with the same screws as elastic members (move). A tight
// piece turns loose in the very step in which a screw would let its faces slide or part, and tight again once nothing has slid for a while. SI units, axes
// of the base. Positions are those at which everything was built.
namespace phys {
struct Member {
 double mass=0;V centre{},inertia{};int base=0,lies=-1,within=-1;bool there=false,fixed=false,fits=false;V leaves{};      // leaves: the way on which it is taken off; lies: what bears it if no screw holds it; fits: pressed, wedged, clipped or threaded there, so that it stays without a screw; within: the housing that it was built into; fixed: moves with its base
 // State.
 bool loose=false,landed=true;V x{},v{},w{};Q q{};V way{},turned{};double quiet=0,patience=1,rested=-1e9;      // rested: when it last came to rest, on the clock `lived`
 // Worked out by plan().
 int root=-1,node=-1;bool adrift=false;double m=0;V c{},i{};M R{},I{};V push{},twist{};      // of a loose piece with all that sits tight on it; push and twist from outside, about c
 double beaten=0;long beats=0;bool hit=false;          // J that its motion has lost to what it strikes, and how often it has struck
 V place(V p)const{return c+x+R*(p-c);}
};
// A point of piece b in piece a. A ring on a rod: the rod points along `axis`, has `room` round it, and the ring can go `reach` along it, then it meets a stop
// or, when `open`, leaves. A rope between `at` on b and `to` on a, `reach` long. A pad pressed by `reach` as built, along the axis away from a, and solid
// after another `room`.
struct Tie {
 enum Kind {ring,rope,pad,bore};int kind=ring,b=-1,a=-1;V at{},to{},axis{0,1,0};double room=0,reach=0,rate=0,yield=1e30,strength=1e30;bool open=false;
 double rod=0,bush=0;                                 // m, radius of the rod and length of the ring on it: friction holds the turning, the length holds the leaning. Of a rope: N m with which its ends resist turning
 double area=0,limit=0,used=0;                         // m2 of its thinnest section, the stress amplitude that this stands for 2 million blows, Pa, and the share of its life that is gone
 double peak=0,most=0;                                // N, the hardest pull of the blow that is on, and of all so far
 int by=-1;                                           // the screw that clamps its end, if there is one: no clamp, no hold, and it slips out from under a weak one
 double lag=0;                                        // s, by which the force of a pad is behind: loss factor over angular frequency
 double set=0;bool gone=false;double load=0;V stood{};      // stood: as in Screw
};
// A piece without screws of its own is held by what others press on it. Screw `screw` clamps `piece` between the pieces a and b.
struct Pinch {int piece,screw,a,b;};
struct Bulk {                                          // a box, a cylinder along its own y with the radius half.x, the hollow of a housing, which keeps in what was built inside it, or the metal as drawn: surface `metal`, with the box round it
 enum Kind {box,round,hollow,drawn};int piece=-1,kind=box;V at{},half{};M turn{};int metal=-1;
};
constexpr double engaged=.005;      // m: as deep as the teeth of a chain drive or the lip of a flange (estimate)
struct Push {int piece=-1,screw=-1,signal=0;V force{},moment{};bool air=false,follows=false;};         // per unit of the signal; on a piece about its centre, or on one screw. Air: only while the piece is tight, a loose one gets its own. Follows: it goes along with the piece
struct Signal {                                         // a load now, and what it swings by at a rate too fast to follow
 double mean=0,swing=0,hertz=0;
 double sum=0,square=0,rate=0,last=0;                  // what it has done since the last look
};
struct Floor {V at{},up{0,1,0},pace{};};                // the ground below or above a point, as the base sees it: where, which way is up, and how it slips by
struct Base {
 V at{},a{},alpha{},own{},own_turn{},w{},was{},hum{};double hertz=0,phase=0;       // what it feels at the place `at`: acceleration less gravity, 1/s2, 1/s; a hum of a running machine on top; `own` is that part of them that loose pieces gave it since the last step, `was` its pace in that step
 V force{},moment{};                                   // what loose pieces give back to it, about `at`
 double mass=0;M inertia{};                             // with all its pieces, about `at`; mass 0: nothing that hangs on it changes how it moves
 double sum[6]{},square[6]{},rate[6]{},last[6]{};long n=0;double free=1e30;
};
struct Holding {
 std::vector<Member> pieces;std::vector<Screw> screws;std::vector<Tie> ties;std::vector<std::array<int,2>> stack;std::vector<Bulk> shapes;      // stack: the first piece sits on the second, face on face
 std::vector<Push> pushes;std::vector<Signal> signals;
 std::array<Base,6> bases{};
 bool planned=false;int loose_count=0;double clock=0;

 // ---------- the graph ----------
 struct Pull {int channel;V f,m;};                     // channel 0-5: unit acceleration and unit angular acceleration of the base; then the signals
 // On one screw: along it, sideways, and what leans and turns the part on it, as a force at the pressed ring. Seven digits do; there are some 6,000 of these.
 struct Share {int channel;float axial,tilt,twist,x,y,z;
  Share(int c,double along,double lean,double turn,V aside):channel(c),axial(float(along)),tilt(float(lean)),twist(float(turn)),x(float(aside.x)),y(float(aside.y)),z(float(aside.z)){}
  V side()const{return {x,y,z};}};
 std::vector<std::vector<Pull>> asked;bool stale=false;      // what each tight piece has to bear for a unit of each load; whether some hosts have an old share of that
 std::vector<std::vector<Share>> parts;std::vector<int> order,nodes;std::vector<std::vector<int>> own,knot,hung;      // own: screws of each piece; knot: rings that it hangs on now; hung: all ties that it was hung on
 std::vector<std::vector<Pinch>> nip;std::vector<double> band,limit;
 struct Weak {double at;std::array<double,6> per;int piece;};              // the piece may let go only where the sum of per |a| and per |alpha| passes 1; `at` is a bound for |a| + |alpha|, to sort by
 std::array<std::vector<Weak>,6> weak;std::vector<int> riding;
 // What the bases and signals have done over a time: sums, and after work_out() means, mean squares about them and the rates of the swings in Hz.
 struct Look {struct On {double sum=0,square=0,rate=0;void add(const On& a){sum+=a.sum;square+=a.square;rate+=a.rate;}
   void work_out(double n,double slow){const double m=sum/n,v=std::max(0.,square/n-m*m);rate=v>1e-6*m*m && v>0?std::clamp(crossing_rate(v,rate/n),slow,400.):slow;sum=m;square=v;}};
  std::vector<On> on;long n=0;double seconds=0;                       // six for each base, then the signals
  void work_out(){for(std::size_t k=0;k<on.size();k++)on[k].work_out(n,k<36?.2:.02);}};
 Look look,long_look;int looks=0;std::vector<char> calm;std::vector<int> awake;bool sorted_out=false;double lived=0;      // awake: the screws that are not calm, once sorted out
 double back_rate(const Screw& s)const{return s.rate/s.phi;}           // of the faces; that of the shank is rate/(1-s.phi), both in series give `rate`
 bool clamps(const Screw& s)const{return s.holds() && s.clamp>0;}
 bool fast(const Tie& t)const{return !t.gone && (t.by<0 || clamps(screws[t.by]));}
 double grip(const Tie& t)const{return t.by<0?t.strength:std::min(t.strength,hold(t.by)*screws[t.by].clamp);}
 double hold(int i)const{return screws[i].stick*(band.empty()?1.:band[i]);}
 void size(int pieces_,int screws_){pieces.resize(pieces_);screws.resize(screws_);band.assign(screws_,1.);parts.resize(screws_);planned=false;}
 // Which screws clamp a piece that has none itself. It lies in a stack: something sits on it, and in the end a piece that is screwed to one below it: these
 // screws press the whole stack together. Where nothing does, something screwed to it may close round what both sit on, as the cap of a rod does. The nearest such pieces
 // count: what lies farther out only presses through them.
 void find_pinches(){
  const int n=int(pieces.size());nip.assign(n,{});std::vector<std::vector<int>> over(n),under(n);std::vector<char> tied_(n,0);for(const auto& c:stack){over[c[1]].push_back(c[0]);under[c[0]].push_back(c[1]);}
  for(const auto& t:ties)if(t.kind==Tie::ring)tied_[t.b]=1;
  auto bare=[&](int p){return own[p].empty() && !tied_[p] && !pieces[p].fits && !pieces[p].fixed;};
  std::vector<int> seen(n,-1),below(n,-1),now,next,down;
  for(int p=0;p<n;p++){if(!bare(p) || over[p].empty())continue;
   down={p};for(std::size_t k=0;k<down.size();k++)for(int q:under[down[k]])if(below[q]!=p)below[q]=p,down.push_back(q);
   now={p};seen[p]=p;std::vector<Pinch> round;
   while(!now.empty() && nip[p].empty() && round.empty()){next.clear();
    for(int q:now)for(int x:over[q]){if(seen[x]==p)continue;seen[x]=p;
     for(int i:own[x]){const int h=screws[i].host;if(h!=p && below[h]==p)nip[p].push_back({p,i,x,h});
      else if(h==p)for(int s:under[x])if(s!=p && std::find(under[p].begin(),under[p].end(),s)!=under[p].end()){round.push_back({p,i,s,s});break;}}
     next.push_back(x);}
    now.swap(next);}
   if(nip[p].empty())nip[p]=round;}
 }
 bool nips(const Pinch& g)const{const auto& s=screws[g.screw];return (clamps(s) || pieces[s.part].fits) && pieces[s.part].there && pieces[g.a].there && pieces[g.b].there;}
 void sort(){                                          // hosts first
  solved.of.clear();own.assign(pieces.size(),{});knot=own;hung=own;auto after=own;for(int i=0;i<int(ties.size());i++)hung[ties[i].b].push_back(i);for(int i=0;i<int(screws.size());i++)if(screws[i].part!=screws[i].host)own[screws[i].part].push_back(i);
  for(const auto& t:ties){after[t.b].push_back(t.a);if(t.kind==Tie::ring)for(int i:own[t.b])if(screws[i].host!=t.a)after[screws[i].host].push_back(t.a);}
  find_pinches();for(const auto& l:nip)for(const auto& g:l){after[g.piece].push_back(g.a);after[g.piece].push_back(g.b);}
  std::vector<char> seen(pieces.size(),0);order.clear();
  std::function<void(int)> go=[&](int p){if(p<0 || seen[p])return;seen[p]=1;go(pieces[p].lies);for(int i:own[p])go(screws[i].host);for(int a:after[p])go(a);order.push_back(p);};
  for(int p=0;p<int(pieces.size());p++)go(p);
  rank.resize(pieces.size());for(int k=0;k<int(order.size());k++)rank[order[k]]=k;
 }
 static bool solve6(double (&A)[6][6],double (*b)[6],int n){
  double top=0;for(int i=0;i<6;i++)top=std::max(top,A[i][i]);if(top<=0)return false;
  for(int i=0;i<6;i++){for(int k=0;k<i;k++)for(int j=i;j<6;j++)A[j][i]-=A[j][k]*A[i][k];
   if(A[i][i]<=1e-13*top)return false;
   const double r=1/std::sqrt(A[i][i]);for(int j=i;j<6;j++)A[j][i]*=r;}
  for(int c=0;c<n;c++){double* x=b[c];for(int i=0;i<6;i++){for(int k=0;k<i;k++)x[i]-=A[i][k]*x[k];x[i]/=A[i][i];}
   for(int i=5;i>=0;i--){for(int k=i+1;k<6;k++)x[i]-=A[k][i]*x[k];x[i]/=A[i][i];}}
  return true;
 }
 // Stiffness of everything that holds tight piece p, about its centre. Returns how many things hold it.
 int stiffness(int p,double (&K)[6][6])const{
  const auto& a=pieces[p];int many=0;
  auto add=[&](V d,V t,double k){const double j[6]={d.x,d.y,d.z,t.x,t.y,t.z};for(int x=0;x<6;x++)for(int y=0;y<=x;y++)K[x][y]+=k*j[x]*j[y];};
  for(int i:own[p]){const auto& s=screws[i];if(!clamps(s) || !pieces[s.host].there)continue;many++;const Springs q(*this,s);const V r=s.at-a.centre;
   add(s.axis,cross(r,s.axis),q.n);add(q.e1,cross(r,q.e1),q.t);add(q.e2,cross(r,q.e2),q.t);add({},s.axis,q.lean);add({},q.e1,q.lean);add({},q.e2,q.lean);}
  for(int i:knot[p]){const auto& t=ties[i];if(t.gone || t.kind!=Tie::ring || !pieces[t.a].there)continue;many++;const V r=t.at-a.centre,e1=side_of(t.axis),e2=cross(t.axis,e1);
   add(e1,cross(r,e1),t.rate);add(e2,cross(r,e2),t.rate);if(!t.open)add(t.axis,cross(r,t.axis),t.rate);}
  for(const auto& g:nip[p]){if(!nips(g))continue;many++;const auto& s=screws[g.screw];const Springs q(*this,s);const V r=s.at-a.centre;
   add(s.axis,cross(r,s.axis),q.n);add(q.e1,cross(r,q.e1),q.t);add(q.e2,cross(r,q.e2),q.t);add({},s.axis,q.lean);add({},q.e1,q.lean);add({},q.e2,q.lean);}
  return many;
 }
 static V side_of(V n){return unit(std::abs(n.y)<.9?cross(n,V{0,1,0}):cross(n,V{1,0,0}));}
 struct Springs {double n,t,lean;V e1,e2;Springs(const Holding& h,const Screw& s){n=h.back_rate(s)/(1-s.phi);t=.7*s.ease*n;lean=.5*n*s.face()*s.face();e1=side_of(s.axis);e2=cross(s.axis,e1);}};
 // A ring on a piece that is itself screwed to another holds that one: a latch holds its door. It counts for the piece that hangs on it in the end, as long as
 // the screws between them clamp.
 int bearer(const Tie& t)const{
  int p=t.b;for(int n=0;n<8;n++){int on=-1;for(int i:own[p])if(clamps(screws[i]) && pieces[screws[i].host].there){const int h=screws[i].host;if(on>=0 && h!=on)return p;on=h;}
   if(on<0 || on==t.a || pieces[on].fixed)return p;
   p=on;}
  return p;}
 // A joint on its way to rest swings on what holds it. When one whole swing has gone by and no face slid, none opened and nothing flowed, the next, which is
 // weaker, will not do it either: it rests. The slowest swing, s, is no longer than this (the sum of all six squares); below 0 where nothing holds it.
 double swing(int p)const{const auto& a=pieces[p];double K[6][6]{},u[6][6]{};if(stiffness(p,K)<=0)return -1;for(int j=0;j<6;j++)u[j][j]=1;if(!solve6(K,u,6))return -1;
  const V r=a.c-a.centre;const double far=dot(r,r),m[6]={a.m,a.m,a.m,a.i.x+a.m*(far-r.x*r.x),a.i.y+a.m*(far-r.y*r.y),a.i.z+a.m*(far-r.z*r.z)};double all=0;for(int j=0;j<6;j++)all+=u[j][j]*m[j];return 2*pi*std::sqrt(all);}
 // A pin with play lets it rattle until the energy that is left no longer lifts it through that play against what presses it down.
 bool rattles(int p)const{const auto& a=pieces[p];const auto& b=bases[a.base];const double left=.5*(a.m*dot(a.v,a.v)+dot(a.w,a.I*a.w));double least=1e30;
  for(int i:knot[p])if(const auto& t=ties[i];!t.gone && t.kind==Tie::ring && t.room>0)least=std::min(least,t.room);
  return left>a.m*norm(b.a)*least;}
 bool stands(int p)const{double K[6][6]{};double none[1][6]{};return stiffness(p,K)>0 && solve6(K,none,1);}
 // The one body that p is tight on; -1 when nothing holds it or its screws and pins go to two that move apart.
 int holder(int p)const{
  int root=-1;bool two=false,held=false;const auto& a=pieces[p];
  auto root_of=[&](int i){return pieces[i].root<0?i:pieces[i].root;};                     // one that has not had its turn yet is on its own
  auto by=[&](int host){const int r=root_of(host);two|=root>=0 && r!=root && !(pieces[r].fixed && pieces[root].fixed);root=r;};
  for(int i:own[p])if(clamps(screws[i]) && pieces[screws[i].host].there){held=true;by(screws[i].host);}
  if(!knot[p].empty()){for(int i:knot[p]){const auto& t=ties[i];if(!t.gone && t.kind==Tie::ring && pieces[t.a].there)by(t.a);}if(!two && root>=0)held=stands(p);}
  for(const auto& g:nip[p])if(nips(g) && (root_of(g.a)==root_of(g.b) || (pieces[root_of(g.a)].fixed && pieces[root_of(g.b)].fixed))){held=true;by(g.a);}      // two jaws that move apart hold nothing, the next pair still may
  if(!held && (a.fits || (own[p].empty() && knot[p].empty() && nip[p].empty())) && a.lies>=0 && pieces[a.lies].there){root=root_of(a.lies);held=true;}
  return held && !two?root:-1;
 }
 void plan(){
  if(order.size()!=pieces.size())sort();
  // How each piece moves now. Whatever comes free, or leaves a body whose centre of mass then lies elsewhere, goes on with just that motion.
  struct Motion {V c{},x{},v{},w{};Q q{};M R{};};static thread_local std::vector<Motion> had;had.assign(pieces.size(),{});
  for(int p=0;p<int(pieces.size());p++){const auto& a=pieces[p];const int r=a.loose?p:a.root;if(a.loose || (r>=0 && pieces[r].node>=0)){const auto& o=pieces[r];had[p]={o.c,o.x,o.v,o.w,o.q,basis(o.q)};}}
  planned=true;loose_count=0;nodes.clear();for(auto& k:knot)k.clear();
  for(int i=0;i<int(ties.size());i++)if(pieces[ties[i].b].there)knot[bearer(ties[i])].push_back(i);
  for(int p:order){auto& a=pieces[p];a.node=-1;a.root=p;if(!a.there || a.fixed){a.loose=false;continue;}
   const int root=holder(p);
   if(root<0 && !a.loose){a.loose=true;a.landed=false;if(p<int(rode.size()) && rode[p]!=-3)rode[p]=-4;}
   if(!a.loose)a.root=root;
   else {a.node=int(nodes.size());nodes.push_back(p);a.m=0;a.c={};loose_count++;}}
  for(int p:order){auto& a=pieces[p];if(!a.there || a.root<0)continue;auto& r=pieces[a.root];if(r.node<0)continue;r.m+=a.mass;r.c+=a.centre*a.mass;}
  for(int p:nodes){auto& r=pieces[p];r.c=r.c/std::max(r.m,1e-9);r.m=std::max(r.m,.005);r.i={};
   const auto& o=had[p];const V arm=o.R*(r.c-o.c);r.x=o.c+o.x+arm-r.c;r.v=o.v+cross(o.w,arm);r.w=o.w;r.q=o.q;r.R=o.R;}
  for(int p:order){auto& a=pieces[p];if(!a.there)continue;auto& r=pieces[a.root];if(r.node<0)continue;const V d=a.centre-r.c;
   r.i+=a.inertia+V{d.y*d.y+d.z*d.z,d.x*d.x+d.z*d.z,d.x*d.x+d.y*d.y}*a.mass;}
  for(int p:nodes){auto& i=pieces[p].i;const double least=1e-4*pieces[p].m;i={std::max(i.x,least),std::max(i.y,least),std::max(i.z,least)};}
  if(heard_of!=pushes.size())hear();
  // How the load spreads and who may meet whom have nothing to do with each other.
  crew().run(2,1,[&](int i){if(i==0)spread();else{link();if(!nodes.empty() || between.open)meet();}});
  strays.clear();for(int p=0;p<int(pieces.size());p++)if(const auto& a=pieces[p];!a.there || (a.root>=0 && pieces[a.root].node>=0) || dot(a.way,a.way)>0 || dot(a.turned,a.turned)>0)strays.push_back(p);
 }
 // How piece p shares what is asked of it over its screws and pins. `give` hands on what each host has to bear for it. False: nothing clamps it.
 template<class Give> bool clamped(int p,Give give){
  const auto& a=pieces[p];const auto& list=asked[p];double K[6][6]{};if(!stiffness(p,K))return false;
  std::vector<std::array<double,6>> u(list.size());for(std::size_t k=0;k<list.size();k++){auto& x=list[k];u[k]={x.f.x,x.f.y,x.f.z,x.m.x,x.m.y,x.m.z};}
  if(!solve6(K,reinterpret_cast<double(*)[6]>(u.data()),int(u.size())))return true;
  for(int i:own[p]){auto& s=screws[i];if(!clamps(s) || !pieces[s.host].there)continue;
   const V r=s.at-a.centre,arm=s.at-pieces[s.host].centre;const Springs q(*this,s);
   for(std::size_t k=0;k<list.size();k++){const V d{u[k][0],u[k][1],u[k][2]},t{u[k][3],u[k][4],u[k][5]};const V move=d+cross(t,r);
    const double z=dot(move,s.axis);const V side=(move-s.axis*z)*q.t,lean=t*q.lean,f=side+s.axis*(z*q.n);
    const double turn=dot(lean,s.axis);if(band[i]>1)parts[i].push_back({list[k].channel,0,0,norm(lean)/s.face(),f});      // a band rubs in every direction
    else parts[i].push_back({list[k].channel,z*q.n,norm(lean-s.axis*turn)/s.face(),std::abs(turn)/s.face(),side});
    give(s.host,list[k].channel,f,cross(arm,f)+lean);}}
  for(int i:knot[p]){auto& s=ties[i];if(s.gone || s.kind!=Tie::ring || !pieces[s.a].there)continue;const V r=s.at-a.centre,arm=s.at-pieces[s.a].centre;
   for(std::size_t k=0;k<list.size();k++){V move=V{u[k][0],u[k][1],u[k][2]}+cross(V{u[k][3],u[k][4],u[k][5]},r);if(s.open)move=move-s.axis*dot(move,s.axis);const V f=move*s.rate;give(s.a,list[k].channel,f,cross(arm,f));if(s.b!=p)give(s.b,list[k].channel,-f,cross(s.at-pieces[s.b].centre,-f));}}      // the piece with the ring stands between them
  for(const auto& g:nip[p]){if(!nips(g))continue;const auto& s=screws[g.screw];const Springs q(*this,s);const V r=s.at-a.centre;      // both faces that press on it bear half
   for(std::size_t k=0;k<list.size();k++){const V t{u[k][3],u[k][4],u[k][5]},move=V{u[k][0],u[k][1],u[k][2]}+cross(t,r);const double z=dot(move,s.axis);const V f=((move-s.axis*z)*q.t+s.axis*(z*q.n))*.5,lean=t*(.5*q.lean);
    for(int to:{g.a,g.b})give(to,list[k].channel,f,cross(s.at-pieces[to].centre,f)+lean);}}
  return true;
 }
 void on_screw(const Push& x){const auto& s=screws[x.screw];const double z=dot(x.force,s.axis);parts[x.screw].push_back({6+x.signal,z,0,0,x.force-s.axis*z});}
 // How a unit of each load splits over the screws of the tight pieces, from the outermost piece inwards. The answer for a piece follows from what is asked of
 // it and from the stiffness of what holds it alone: where both are the same to the last bit, that of the last time stands. Not part of the state: empty, it only costs time.
 struct Solved {struct On {int to,channel;V f,m;};struct One {bool good=false;std::vector<double> key;std::vector<Pull> asked;std::vector<On> passed;std::vector<int> count;int state=-1;V centre{},inertia{};double mass=0;int lies=-1;};std::vector<One> of;std::vector<Push> pushes;std::array<V,6> at{};};
 Solved solved;
 // All that enters stiffness() and may change: which things hold it, and how stiffly.
 void held_by(int p,std::vector<double>& key)const{
  key.clear();auto of_screw=[&](const Screw& s){key.push_back(clamps(s) && pieces[s.host].there?s.ease:-1);key.push_back(s.rate);};
  for(int i:own[p])of_screw(screws[i]);
  for(int i:knot[p]){const auto& t=ties[i];key.push_back(i);key.push_back(t.gone || !pieces[t.a].there?-1:t.rate);}
  for(const auto& g:nip[p]){key.push_back(nips(g));of_screw(screws[g.screw]);}
 }
 static bool same(V x,V y){return x.x==y.x && x.y==y.y && x.z==y.z;}
 void spread(){
  const std::size_t all=pieces.size();calm.assign(screws.size(),0);sorted_out=false;auto& on=asked;for(std::size_t i=0;i<screws.size();i++)if(screws[i].part==screws[i].host)parts[i].clear();
  // Whose load may have changed: whatever itself or its hold is other than last time, and all that bears it. The others keep what was asked of them.
  static thread_local std::vector<char> other;static thread_local std::vector<double> now;other.assign(all,0);
  if(solved.of.size()!=all || on.size()!=all || solved.pushes.size()!=pushes.size()){solved.of.assign(all,{});on.assign(all,{});solved.pushes=pushes;}
  else for(std::size_t k=0;k<pushes.size();k++){auto& x=solved.pushes[k];const auto& y=pushes[k];if(x.piece==y.piece && x.screw==y.screw && x.signal==y.signal && same(x.force,y.force) && same(x.moment,y.moment))continue;
   for(int p:{x.piece,y.piece})if(p>=0)other[p]=1;
   x=y;}
  for(int n=int(order.size())-1;n>=0;n--){const int p=order[n];const auto& a=pieces[p];auto& old=solved.of[p];const int state=!a.there || a.fixed?0:a.loose?1:2;
   if(old.state!=state || old.mass!=a.mass || old.lies!=a.lies || !same(old.centre,a.centre) || !same(old.inertia,a.inertia) || !same(solved.at[a.base],bases[a.base].at)){old.state=state;old.mass=a.mass;old.lies=a.lies;old.centre=a.centre;old.inertia=a.inertia;other[p]=1;}
   if(state==2 && !other[p]){other[p]=!old.good;if(!other[p]){held_by(p,now);other[p]=old.key!=now;}}
   if(!other[p])continue;
   for(const auto& x:old.passed)other[x.to]=1;
   if(state<2){old.passed.clear();continue;}
   for(int i:own[p])other[screws[i].host]=1;
   for(int i:knot[p]){other[ties[i].a]=1;other[ties[i].b]=1;}
   for(const auto& g:nip[p]){other[g.a]=1;other[g.b]=1;}
   if(a.lies>=0)other[a.lies]=1;}
  for(int b=0;b<6;b++)solved.at[b]=bases[b].at;
  const std::size_t wide_=6+signals.size();static thread_local std::vector<int> slot;slot.resize(std::max(slot.size(),all*wide_));      // where each load stands in the list of each piece
  for(std::size_t p=0;p<all;p++)if(other[p]){on[p].clear();std::fill_n(slot.begin()+std::ptrdiff_t(p*wide_),wide_,-1);}
  auto give=[&](int p,int channel,V f,V m){if(!other[p] || pieces[p].fixed)return;int& k=slot[std::size_t(p)*wide_+std::size_t(channel)];if(k<0){k=int(on[p].size());on[p].push_back({channel,f,m});}else{auto& x=on[p][std::size_t(k)];x.f+=f;x.m+=m;}};
  for(const auto& x:pushes)if(x.piece>=0 && pieces[x.piece].there)give(x.piece,6+x.signal,x.force,x.moment);
  for(int n=int(order.size())-1;n>=0;n--){const int p=order[n];auto& a=pieces[p];auto& old=solved.of[p];if(!a.there || a.fixed || a.loose){old.good=false;for(int i:own[p])parts[i].clear();continue;}
   if(!other[p]){for(std::size_t k=0;k<own[p].size();k++)parts[own[p][k]].erase(parts[own[p][k]].begin()+old.count[k],parts[own[p][k]].end());
    for(const auto& x:old.passed)give(x.to,x.channel,x.f,x.m);
    continue;}
   for(int k=0;k<3;k++){const V e{k==0?1.:0.,k==1?1.:0.,k==2?1.:0.};give(p,k,e*-a.mass,{});give(p,3+k,cross(e,a.centre-bases[a.base].at)*-a.mass,-V{e.x*a.inertia.x,e.y*a.inertia.y,e.z*a.inertia.z});}
   auto& list=on[p];held_by(p,now);
   if(old.good && old.key==now && std::equal(list.begin(),list.end(),old.asked.begin(),old.asked.end(),[](const Pull& x,const Pull& y){return x.channel==y.channel && same(x.f,y.f) && same(x.m,y.m);})){
    for(std::size_t k=0;k<own[p].size();k++)parts[own[p][k]].erase(parts[own[p][k]].begin()+old.count[k],parts[own[p][k]].end());
    for(const auto& x:old.passed)give(x.to,x.channel,x.f,x.m);
    continue;}
   for(int i:own[p])parts[i].clear();
   old.key=now;old.asked=list;old.passed.clear();old.count.clear();
   old.good=clamped(p,[&](int to,int channel,V f,V m){old.passed.push_back({to,channel,f,m});give(to,channel,f,m);});
   for(int i:own[p])old.count.push_back(int(parts[i].size()));
   if(!old.good){if(a.lies>=0)for(auto& x:list)give(a.lies,x.channel,x.f,x.m+cross(a.centre-pieces[a.lies].centre,x.f));continue;}
  }
  for(int p:order)for(int i:knot[p])if(const int b=ties[i].b;b!=p && !pieces[p].loose)share_anew(b);
  stale=false;
  for(const auto& x:pushes)if(x.screw>=0)on_screw(x);
  for(int i=0;i<int(screws.size());i++){auto& s=screws[i];if(s.part!=s.host)continue;const double m=8000*s.area*1.6*s.length;      // a nut or plug on its own piece shakes with its own mass
   for(int k=0;k<3;k++){const V e{k==0?1.:0.,k==1?1.:0.,k==2?1.:0.};const double z=dot(e,s.axis);parts[i].push_back({k,-m*z,0,0,(e-s.axis*z)*-m});}}
  margins();
 }
 Weak bound(int p)const{
  double least=1e30;std::array<double,6> worst{};
  for(int i:own[p]){auto& s=screws[i];if(!clamps(s) || !pieces[s.host].there)continue;const double mu=hold(i),off=mu*(1-s.phi);double have=mu*s.clamp,per=0,turn=0,each[6]{},axial=0;V side{};
   for(auto& x:parts[i])if(x.channel<6){const double cost=norm(x.side())+x.twist+off*(std::abs(double(x.axial))+x.tilt);each[x.channel]+=cost;(x.channel<3?per:turn)+=cost;}
    else {const auto& q=signals[x.channel-6];const double on=std::abs(q.mean)+q.swing;if(on==0)continue;      // the loads known now add up as they point; what a shake adds may point any way
     side+=x.side()*q.mean;axial+=x.axial*q.mean+std::abs(double(x.axial))*q.swing;have-=norm(x.side())*q.swing+(x.twist+off*x.tilt)*on;}
   have-=norm(side)+off*std::max(0.,axial);
   const double part=1/std::max(1e-9,have);for(int k=0;k<6;k++)worst[k]=std::max(worst[k],each[k]*part);least=std::min(least,have/std::max(1e-12,std::max(per,turn)));}
  return {least,worst,p};
 }
 // The smallest shake of each base at which the first screw of each tight piece would let go.
 void margins(bool all=true){                          // or only of pieces with a screw that is not calm, see rest()
  if(!all && sorted_out){static thread_local std::vector<int> list;list.clear();for(int i:awake)if(screws[i].part!=screws[i].host)list.push_back(screws[i].part);renew(list);return;}
  for(auto& w:weak)w.clear();
  riding.clear();limit.assign(pieces.size(),1e30);
  for(int p:order){auto& a=pieces[p];if(!a.there || a.fixed || a.loose)continue;const Weak w=bound(p);limit[p]=w.at;if(pieces[a.root].fixed)weak[a.base].push_back(w);else riding.push_back(p);}
  for(int b=0;b<6;b++)in_order(b);
 }
 void in_order(int b){auto& w=weak[b];std::sort(w.begin(),w.end(),[](const Weak& x,const Weak& y){return x.at<y.at;});bases[b].free=w.empty()?1e30:w[0].at;}
 void renew(const std::vector<int>& list){             // the same for these pieces alone
  static thread_local std::vector<char> mine;mine.assign(pieces.size(),0);bool touched[6]{};
  for(int p:list)if(const auto& a=pieces[p];a.there && !a.fixed && !a.loose)mine[p]=1,touched[a.base]=true;
  for(int b=0;b<6;b++)if(touched[b]){for(auto& w:weak[b])if(mine[w.piece]){w=bound(w.piece);limit[w.piece]=w.at;}in_order(b);}
  for(int p:riding)if(mine[p])limit[p]=bound(p).at;
 }
 // Exactly: would tight piece p move right now? A screw whose friction is spent creeps until the others bear more of the load, and that stays so. As long as
 // some way to share the load leaves every screw within its friction, the piece holds (static theorem of limit analysis).
 bool gives(int p){return lets_go(p,bases[pieces[p].base]);}
 bool lets_go(int p,Base b){
  bool no=false;int round=0;for(;round<12 && !no;round++){no=!yields(p,b);if(!no)share_anew(p);}
  if(round>1)renew({p});
  return !no && yields(p,b);
 }
 // Only its own screws share anew: its hosts bear the same in sum, and `rest` splits that afresh where it goes to several of them.
 void share_anew(int p){
  if(p<int(solved.of.size()))solved.of[p].good=false;
  for(int i:own[p])parts[i].clear();      // never a nut on its own piece, see sort()
  clamped(p,[](int,int,V,V){});for(const auto& x:pushes)if(x.screw>=0 && screws[x.screw].part==p)on_screw(x);stale=true;
 }
 // The same for one state of its base; a screw that is asked for too much gives way in proportion.
 bool yields(int p,const Base& b){
  bool found=false;
  const double now[6]={b.a.x,b.a.y,b.a.z,b.alpha.x,b.alpha.y,b.alpha.z};
  for(int i:own[p]){auto& s=screws[i];if(!clamps(s) || !pieces[s.host].there)continue;double axial=0,tilt=0,extra=0;V side{};
   for(auto& x:parts[i]){
    if(x.channel<6){const double q=now[x.channel];axial+=x.axial*q;tilt+=x.tilt*std::abs(q);extra+=x.twist*std::abs(q);side+=x.side()*q;if(x.channel<3){const double h=std::abs((&b.hum.x)[x.channel]);extra+=h*(norm(x.side())+x.twist);axial+=h*std::abs(double(x.axial));}}
    else {const auto& q=signals[x.channel-6];axial+=x.axial*q.mean+std::abs(double(x.axial))*q.swing;tilt+=x.tilt*(std::abs(q.mean)+q.swing);side+=x.side()*q.mean;extra+=norm(x.side())*q.swing+x.twist*(std::abs(q.mean)+q.swing);}}
   const double free=hold(i)*std::max(0.,s.clamp-(1-s.phi)*std::max(0.,axial)-(1-s.phi)*tilt);
   if(norm(side)+extra>free){found=true;s.ease=std::max(1e-3,s.ease*std::clamp(.97*free/(norm(side)+extra),.1,.97));}}
  return found;
 }
 void release(int p){auto& a=pieces[p];if(a.loose || a.fixed || !a.there)return;a.quiet=0;planned=false;
  if(const auto& r=pieces[a.root];a.root!=p && r.node>=0){a.c=r.c;a.x=r.x;a.v=r.v;a.w=r.w;a.q=r.q;}else{a.x=a.v=a.w={};a.q={};}
  a.loose=true;a.landed=false;if(p<int(rode.size()) && rode[p]!=-3)rode[p]=-4;
  a.patience=lived-a.rested<1?std::min(64.,2*a.patience):1;}
 // ---------- tight screws at work ----------
 // `seconds` of drive: what the bases have felt since the last look works on every tight screw. Returns whether a clamp has changed.
 bool rest(double seconds,double cycles=2e4){
  tally();lived+=seconds;
  // A screw that uses less than a tenth of what lets it creep, and of its endurance, is looked at only every eighth time, over all of that time: were the
  // whole shake of the long look packed into one short one, it would be sqrt(8) times as strong, and still be short of the half where creeping starts.
  constexpr int RARE=8;constexpr double CALM=.1;
  if(calm.size()!=screws.size())calm.assign(screws.size(),0);
  if(long_look.on.size()!=36+signals.size()){long_look={};long_look.on.resize(36+signals.size());}
  bool changed=false;const long n=std::max(1L,bases[0].n);look.on.resize(36+signals.size());
  for(std::size_t k=0;k<signals.size();k++){auto& q=signals[k];look.on[36+k]={q.sum,q.square,q.rate};q.sum=q.square=q.rate=0;}
  for(int b=0;b<6;b++){auto& a=bases[b];for(int k=0;k<6;k++){look.on[6*b+k]={a.sum[k],a.square[k],a.rate[k]};a.sum[k]=a.square[k]=a.rate[k]=0;}a.n=0;}
  look.n=n;look.seconds=seconds;
  for(std::size_t k=0;k<look.on.size();k++)long_look.on[k].add(look.on[k]);
  long_look.n+=n;long_look.seconds+=seconds;const bool all=++looks>=RARE;
  look.work_out();if(all)long_look.work_out();
  const int count=all || !sorted_out?int(screws.size()):int(awake.size());
  for(int k=0;k<count;k++){const int i=all || !sorted_out?k:awake[k];const bool rare=calm[i];if(rare && !all)continue;auto& s=screws[i];if(!s.holds() || s.clamp<=0)continue;
   const Look& now=rare?long_look:look;const double seconds=now.seconds;double near=pieces[s.part].loose;const auto& p=pieces[s.part];if(!p.there || !pieces[s.host].there)continue;
   const double was=s.clamp;const int b=p.base;double often=1;
   if(!p.loose && !parts[i].empty()){
    double axial=0,random=0,rates=0,pull=0,beat=0,beats=0,swing=0;V side{};
    for(auto& x:parts[i]){const double sq=dot(x.side(),x.side())+double(x.twist)*x.twist;
     if(x.channel<6){const auto& g=now.on[6*b+x.channel];const double v=g.square;side+=x.side()*g.sum;axial+=x.axial*g.sum;random+=sq*v;rates+=sq*v*g.rate;pull+=(double(x.axial)*x.axial+double(x.tilt)*x.tilt)*v;
      if(x.channel<3){const double h=std::abs((&bases[b].hum.x)[x.channel]);if(h>0){beat+=h*std::sqrt(sq);swing+=h*std::abs(double(x.axial));}beats=std::max(beats,bases[b].hertz);}}
     else {const auto& q=signals[x.channel-6];const auto& g=now.on[30+x.channel];const double mean=g.sum,v=g.square;if(mean==0 && v==0 && q.swing==0)continue;side+=x.side()*mean;axial+=x.axial*mean+x.tilt*std::abs(mean);random+=sq*v;rates+=sq*v*g.rate;pull+=(double(x.axial)*x.axial+double(x.tilt)*x.tilt)*v;beat+=std::sqrt(sq)*q.swing;swing+=(std::abs(double(x.axial))+x.tilt)*q.swing;if(sq*q.swing>0 || x.axial*q.swing!=0)beats=std::max(beats,q.hertz);}}
    const double give=(1-s.phi)/(.7*s.ease*back_rate(s)),force=s.clamp+s.phi*std::max(0.,axial),aside=norm(side)*give,rough=random>0?rates/random:1.;
    const double slide=seconds*(rough*creeping_slip(s,1.41421356*std::sqrt(random)*give,aside,force)+beats*creeping_slip(s,beat*give,aside,force));
    if(slide>0 && band[i]<=1){const double back=turned_back(s,slide,force);if(back>0)turn(s,-std::min(back,s.turns));}
    // The shank feels its share of what pulls and leans; 1.8 rms stands for the swings of a random load in the fifth power (Rayleigh).
    auto feels=[&](double x){return .5*(s.shank(axial+x)-s.shank(axial-x))/s.area;};const double hard=feels(swing),wave=feels(1.8*std::sqrt(pull));s.used+=life_used(hard,s.endurance,beats*seconds)+life_used(wave,s.endurance,rough*seconds);
    near=std::max((1.41421356*std::sqrt(random)*give+beat*give+aside)*s.bending()/std::max(1e-9,s.friction()*force),std::max(hard,wave)/s.endurance);
    often=std::max({1.,rough,beats});
   }
   // New faces flatten with the load changes, hot ones creep.
   if((s.flatten>0 && s.done<1-1e-6) || s.creep>0){const double done=bedding(s.done,often*seconds,cycles),more=(done-s.done)*s.flatten*std::min(1.,s.clamp/(.1*s.yield))+s.creep*seconds;s.done=done;if(more>0){s.bed+=more;turn(s,0);}}
   if(s.used>=1){s.turns=s.clamp=s.good=0;planned=false;}
   changed|=std::abs(was-s.clamp)>1e-3*was;if(all)calm[i]=near<CALM;
  }
  if(all){long_look={};looks=0;awake.clear();for(int i=0;i<int(screws.size());i++)if(!calm[i] && clamps(screws[i]))awake.push_back(i);sorted_out=true;}
  if(stale)spread();else margins(all);
  return changed;
 }
 // ---------- loose pieces ----------
 struct Line {int b,a;V lb,tb,la,ta;double f,k;int c=-1,d=-1;V lc{},tc{},ld{},td{};};      // c, d: the bases under b and a, where these are two;       // force f on b along the row, k = h c + h h rate over h
 // due: way that the two pieces must have gone before the point can touch. A point touches the face through which it came: of a box the axis `via` (1 to 3, with
 // its sign; of a cylinder 1 is its side and 2 an end), of drawn metal the plane at `on` with the normal `side`, on whose outside it it was last seen at `from`, after the way `seen`. `sure`: it has touched, and may, see hooks().
 struct Hit {V point;double allow;int via=0;V side{},on{},from{};double seen=-1;bool sure=false,begun=true,spare=false;double told=0;};      // begun: it knows its side; a point that has never been near does not
 struct Tuft {V at;double r;int from,n;};                // some points of a shape next to each other in its list, and a ball round them
 struct Patch {int tuft;bool rim=false;double due=0;int first=-1,count=0;};      // a tuft of a pair, and its points once it has unfolded
 std::vector<std::vector<Tuft>> tufts,rim_tufts;
 struct Pair {int shape,host;double due=0;bool opened=false,ringed=false;int first=0,count=0;};      // points of `shape` against `host`
 // Who may touch whom, from the coarse to the fine: two bodies, two pieces, two shapes, a point and a shape. Each of these keeps the way that the two bodies must
 // have gone against each other before it can matter, and until then nobody asks.
 // Two bases that nothing keeps in their places against each other any more, a machine off its mounts in the shell that it stood in. What rides on the one then
 // meets what rides on the other. `turn` and `zero` lead from the axes of base `one` to those of base `two`; `v` and `w`: how `one` moves against `two` at `at`, there.
 struct Between {bool open=false;int one=5,two=0;M turn{};V zero{},v{},w{},at{};double size=0;V home{};M home_turned{};} between;
 bool across(int p,int m)const{return pieces[p].base!=pieces[m].base;}
 bool meet_there(int p,int m)const{const int a=pieces[p].base,b=pieces[m].base;return a==b || (between.open && ((a==between.one && b==between.two) || (a==between.two && b==between.one)));}
 V over(int p,int m,V x)const{return !across(p,m)?x:pieces[p].base==between.one?between.turn*x+between.zero:transpose(between.turn)*(x-between.zero);}      // a place on the base of p in the axes of the base of m
 V over_turn(int p,int m,V x)const{return !across(p,m)?x:pieces[p].base==between.one?between.turn*x:transpose(between.turn)*x;}
 V drift(int p,int m,V x)const{                        // how fast the base of p passes that of m at the place x, axes and place of the latter
  if(!across(p,m))return {};
  if(pieces[p].base==between.one)return between.v+cross(between.w,x-between.at);
  const V there=between.turn*x+between.zero;return transpose(between.turn)*(between.v+cross(between.w,there-between.at))*-1;}
 struct Couple {int a,b;double went=0,stride=0,due=0;int first=-1;bool apart=false;int one=-1,two=-1,count=0;};      // the loose bodies a and b (-1: what is held): m that any point of the one may have gone against the other, and may go in the next step
 struct Touching {int i,piece,host;double d;V p,here,v,out,rb,ra,spot,off;};      // point i of a neighbourhood as it touches: how deep, where on either side, how fast it comes, which way out; spot, off: where and which way out in the axes of the second piece
 struct Bunch {int next=-1,first=-1,count=0;double due=1e30;};std::vector<Bunch> bunches;      // some neighbourhoods of a couple, so that not every one of thousands is looked at when one is due
 struct Beside {int p=0,m=0,couple=-1;double zero=0,due=0,looked=-1;bool ringed=false;int spared=0;double dent=0;unsigned felt_at=0;bool away=false;int bunch=-1;std::vector<Pair> pairs;std::vector<Patch> patches;std::vector<Hit> hits;std::vector<double> dues;std::vector<Touching> felt;};      // two pieces of them; their way is that of the couple and `zero`; looked: the way at which their shapes were compared, -1 never
 std::vector<Couple> couples;std::vector<Beside> besides;std::vector<int> coupled,crossed,holes,spare_couples,spare_bunches,leaving;struct Ends {int p,m,next,spare;double due;};std::vector<Ends> ends;long rings=0;      // ends: the two pieces of each neighbourhood, or the number after the last piece for a hole, the next in its bunch, and the way of the couple at which it is due; coupled: the couple of any two bodies; crossed: of any two on two bases
 struct Walk {V home{};Q home_turned{};V was{};Q was_turned{};double looked=-1e30,size=0;V anchor{};Q laid{};double still=0;bool dozes=false;V felt{},felt_turn{},blown{};double round=.04;};std::vector<Walk> walks;      // of each loose body: where it was when its neighbours were sought, where and when when the ground was, and its farthest point from its centre
 bool met=false;
 struct Low {int node,piece;V point;int at,key;double deep;V asked{},floor{},up{};};      // a point near the ground (asked, floor, up: the ground as it was last asked for, there and in the axes of the world), its rows, and how far it was below it when its piece came free: that much bears nothing, and it never grows
 std::vector<Low> low;std::function<Floor(int base,V at)> ground;std::function<double(int base,V at)> above;std::function<Floor(int base,V at,V& asked,V& floor,V& up)> ground_near;      // above: how high over the ground, upright, or nothing

 std::vector<Line> lines;std::vector<int> busy,tied;std::vector<double> rhs;
 double knock=0;
 // A corner or panel pressed `d` deep that leaves at the speed `off`: 1 MN/m until it yields at 6 kN (some square centimetres of light alloy sheet or
 // plastic). Beyond that it dents: it resists what comes on, gives nothing back, and the dent stays. Inside it rubs: a stress that lags by 3 ms leaves 20
 // to 30 kg a fifth of their speed after a blow. All three are estimates.
 // `mean` is for the friction: the force after the step, with a piece that gives way as 1/`light` kg would.
 static constexpr double creep=3e-5;                     // m/s below which rubbing faces stick: they give way like a thick oil, slower than anybody sees
 struct Press {double f,k,mean,dent;};
 // `many`: a corner that stands for several.
 static Press press(double d,double off,double h,double light,double many=1){
  const double stiff=1e6*many,most=6e3*many;constexpr double give=.006,lag=.003;const double f=stiff*std::clamp(d,0.,give),c=stiff*(d>0?h+lag:h),all=d>0?f-c*off:stiff*(d-h*off);
  if(all<=0)return d>0?Press{f,f/off,f-f/(1+f/off*h*light),0}:Press{0,0,0,0};      // it does not stick
  if(all<=most)return {d>0?f:stiff*d,c,std::max(0.,(d>0?f:stiff*d)-c*off/(1+c*h*light)),0};
  // It yields. The force is what the face bears, and it is gone where the spring would let go, as it is without yielding: one that stayed as it is for a whole step
  // would throw a washer of 5 g away at 1200 m/s.
  const double free=d>0?f/c:d/h,hard=most/(free-off),mean=most/(1+hard*h*light);return {hard*free,hard,mean,std::max(0.,d-h*(off+h*light*mean)-give)};}
 std::vector<int> left,pushed;                          // roots of pieces that nothing holds any more and that have gone their way; the engine takes them
 // How far the two sides of a screw or tie are from where they were built, in the frame of the base.
 V apart(const Screw& s)const{return place(s.part,s.at)-place(s.host,s.at)+s.stood;}
 V apart(const Tie& t)const{return place(t.b,t.at)-place(t.a,t.kind==Tie::rope?t.to:t.at)+t.stood;}
 V place(int p,V at)const{const auto& r=pieces[pieces[p].root];return r.node<0?at:r.place(at);}
 V speed(int p,V at)const{const auto& r=pieces[pieces[p].root];return r.node<0?V{}:r.v+cross(r.w,r.R*(at-r.c));}
 V turnpace(int p)const{const auto& r=pieces[pieces[p].root];return r.node<0?V{}:r.w;}
 int node(int p)const{return pieces[pieces[p].root].node;}
 void link(){
  busy.clear();tied.clear();met=false;pushed.clear();if(nodes.empty())return;
  for(int i=0;i<int(screws.size());i++){auto& s=screws[i];if(s.part==s.host || !s.holds() || !pieces[s.part].there || !pieces[s.host].there)continue;
   if(pieces[s.part].root!=pieces[s.host].root && (node(s.part)>=0 || node(s.host)>=0))busy.push_back(i);}
  for(int i=0;i<int(ties.size());i++){auto& t=ties[i];if(t.gone || !pieces[t.a].there || !pieces[t.b].there)continue;if(pieces[t.a].root!=pieces[t.b].root)tied.push_back(i);}
  // Pieces that hang together stand next to each other in the matrix, the one with most neighbours last.
  const int n=int(nodes.size());std::vector<std::vector<int>> by(n);auto join=[&](int a,int b){if(a>=0 && b>=0 && a!=b){by[a].push_back(b);by[b].push_back(a);}};
  for(int i:busy)join(node(screws[i].part),node(screws[i].host));
  for(int i:tied)join(node(ties[i].a),node(ties[i].b));
  std::vector<int> seat(n,-1),line;for(;;){int top=-1;for(int k=0;k<n;k++)if(seat[k]<0 && (top<0 || by[k].size()>by[top].size()))top=k;if(top<0)break;
   seat[top]=1;line.push_back(top);for(std::size_t k=line.size()-1;k<line.size();k++)for(int o:by[line[k]])if(seat[o]<0){seat[o]=1;line.push_back(o);}}
  std::vector<char> anchored(n,0);auto pin=[&](int a,int b){if(a>=0 && b<0)anchored[a]=1;if(b>=0 && a<0)anchored[b]=1;};
  for(int i:busy)pin(node(screws[i].part),node(screws[i].host));
  for(int i:tied)if(ties[i].kind!=Tie::pad)pin(node(ties[i].a),node(ties[i].b));      // a pad presses, it holds nothing
  for(bool more=true;more;){more=false;for(int k=0;k<n;k++)if(anchored[k])for(int o:by[k])if(!anchored[o])anchored[o]=1,more=true;}
  for(int k=0;k<n;k++)pieces[nodes[k]].adrift=!anchored[k];
  pushed.clear();for(int i=0;i<int(pushes.size());i++)if(!pushes[i].air && pushes[i].piece>=0 && pieces[pushes[i].piece].there && node(pushes[i].piece)>=0)pushed.push_back(i);
  // What drives a loose piece away pushes as hard on the other side. The base gets that by itself: it bears the change of momentum of the piece, see the end of move().
  std::vector<int> fresh(n);for(int k=0;k<n;k++)fresh[k]=nodes[line[n-1-k]];nodes=fresh;for(int k=0;k<n;k++)pieces[nodes[k]].node=k;
 }
 static double depth(const Bulk& s,V p,V& out){       // of a point given in the axes of the shape; `out` is the way out
  if(s.kind==Bulk::round){const double r=std::hypot(p.x,p.z),a=s.half.x-r,b=s.half.y-std::abs(p.y);if(a<b){out=r>1e-9?V{p.x/r,0,p.z/r}:V{1,0,0};return a;}out={0,p.y<0?-1.:1.,0};return b;}
  const double a=s.half.x-std::abs(p.x),b=s.half.y-std::abs(p.y),c=s.half.z-std::abs(p.z);
  if(a<=b && a<=c){out={p.x<0?-1.:1.,0,0};return a;}if(b<=c){out={0,p.y<0?-1.:1.,0};return b;}out={0,0,p.z<0?-1.:1.};return c;
 }
 // The same through the face by which the point came in. Outside, that is the one it is farthest from.
 static double depth(const Bulk& s,V p,V& out,int& via){
  const double r=s.kind==Bulk::round?std::hypot(p.x,p.z):0,gap[3]={s.half.x-(s.kind==Bulk::round?r:std::abs(p.x)),s.half.y-std::abs(p.y),s.kind==Bulk::round?1e30:s.half.z-std::abs(p.z)};const double* x=&p.x;
  if(std::min({gap[0],gap[1],gap[2]})<=0 || !via){int k=0;for(int i=1;i<3;i++)if(gap[i]<gap[k])k=i;via=(k+1)*(s.kind==Bulk::round && k==0?1:x[k]<0?-1:1);}
  const int k=std::abs(via)-1;const double sign=via<0?-1:1;if(s.kind==Bulk::round && k==0){out=r>1e-9?V{p.x/r,0,p.z/r}:V{1,0,0};return gap[0];}
  out=k==0?V{sign,0,0}:k==1?V{0,sign,0}:V{0,0,sign};return (k==0?s.half.x:k==1?s.half.y:s.half.z)-sign*x[k];}
 // A point against drawn metal, both in the axes in which it was drawn: how deep behind the face that it met. `went`: the way of the two since they met.
 static double depth(const Surface& s,Hit& q,V p,double went){
  // Nothing within the way that it has gone since it was last looked at, and nothing where it is.
  if(!q.via)if(const double none=s.far(p);none>0 && none>norm(p-q.from)){q.from=p;q.seen=went;return -none;}
  constexpr double skin=2e-5,fine=5e-4;const double before=q.via?dot(q.on-p,q.side):-1;
  if(q.via && q.seen>=0 && went-q.seen<fine)return before;
  const V aim=before>0?p+q.side*(before+skin):p;V at,out;q.seen=went;           // on the skin, not behind it
  if(s.crossing(q.from,aim,at,out)){q.via=1;q.on=at;q.side=out;const double d=dot(at-p,out);q.from=p+out*(std::max(d,0.)+skin);return d;}
  if(const double none=s.far(aim);none>0){q.via=0;q.from=p;return -none;}
  const auto n=s.near(aim);if(n.d>1){q.via=0;q.from=p;return -Surface::reach;}
  const V v=aim-n.at;V o=n.n;if(dot(o,v)<0)o=-o;const V aside=v-o*dot(v,o);
  if(norm(aside)>2e-4){q.via=0;q.from=aim;return -std::max(1e-5,norm(p-n.at));}      // beyond its edge
  q.via=1;q.on=n.at;q.side=o;q.from=aim;return dot(n.at-p,o);}
 struct Metals {std::vector<const Surface*> of;} metals;std::vector<int> drawn;std::vector<std::vector<V>> rims;      // the surface of each drawn shape; the drawn shape of each piece or -1; points along the edges of the others, for a thin edge that lies across drawn metal
 // All of them at once, and before any work that is done side by side: there nobody may fill the list, since others read it.
 void know_metals(){if(metals.of.size()==shapes.size())return;std::vector<const Surface*> all(shapes.size(),nullptr);for(std::size_t k=0;k<all.size();k++)if(shapes[k].kind==Bulk::drawn)all[k]=surfaces().get(shapes[k].metal);metals.of.swap(all);}
 const Surface* metal(int k){know_metals();return metals.of[k];}
 V built(int p,V q)const{const auto& r=pieces[pieces[p].root];return r.node<0?q:r.c+transpose(r.R)*(q-r.c-r.x);}      // a place in the axes in which piece p was built
 bool meets(int k,int o)const{const int a=drawn[shapes[k].piece],b=drawn[shapes[o].piece];if(shapes[k].kind==Bulk::hollow || shapes[o].kind==Bulk::hollow)return shapes[k].kind!=Bulk::drawn && shapes[o].kind!=Bulk::drawn;return (a<0 || a==k) && (b<0 || b==o);}      // drawn metal takes the place of the boxes round it, but in a housing
 // Corners and face centres of the shapes, without those that lie inside another shape of the same piece.
 std::vector<std::vector<V>> points;std::vector<std::vector<int>> of;std::vector<V> middle;std::vector<double> wide;      // the shapes of each piece and a ball round them
 // All of it follows from the shapes and the bases of the pieces, which seldom change, so the last answer is kept for the next one.
 struct Surveyed {std::vector<double> of_what;std::vector<std::vector<V>> points,rims;std::vector<std::vector<int>> of,shelter;std::vector<V> middle;std::vector<double> wide;std::vector<int> drawn;std::vector<std::vector<Tuft>> tufts,rim_tufts;};
 void survey(){
  static std::mutex door;static std::shared_ptr<const Surveyed> last;std::vector<double> what;what.reserve(20*shapes.size()+pieces.size()+2);what.push_back(double(shapes.size()));what.push_back(double(pieces.size()));
  for(const auto& s:shapes)for(double x:{double(s.piece),double(s.kind),s.at.x,s.at.y,s.at.z,s.half.x,s.half.y,s.half.z,s.turn.x.x,s.turn.x.y,s.turn.x.z,s.turn.y.x,s.turn.y.y,s.turn.y.z,s.turn.z.x,s.turn.z.y,s.turn.z.z,double(s.metal)})what.push_back(x);
  for(const auto& p:pieces)what.push_back(p.base);
  std::shared_ptr<const Surveyed> old;{std::lock_guard<std::mutex> l(door);old=last;}
  if(old && old->of_what.size()==what.size() && std::memcmp(old->of_what.data(),what.data(),what.size()*sizeof(double))==0){points=old->points;rims=old->rims;of=old->of;shelter=old->shelter;middle=old->middle;wide=old->wide;drawn=old->drawn;tufts=old->tufts;rim_tufts=old->rim_tufts;metals.of.clear();return;}
  look_over();auto now=std::make_shared<Surveyed>(Surveyed{std::move(what),points,rims,of,shelter,middle,wide,drawn,tufts,rim_tufts});std::lock_guard<std::mutex> l(door);last=std::move(now);
 }
 void look_over(){
  points.assign(shapes.size(),{});of.assign(pieces.size(),{});for(int k=0;k<int(shapes.size());k++)of[shapes[k].piece].push_back(k);
  middle.assign(pieces.size(),{});wide.assign(pieces.size(),0);drawn.assign(pieces.size(),-1);rims.assign(shapes.size(),{});metals.of.clear();for(int k=0;k<int(shapes.size());k++)if(shapes[k].kind==Bulk::drawn)drawn[shapes[k].piece]=k;
  for(std::size_t p=0;p<pieces.size();p++){for(int k:of[p])middle[p]+=shapes[k].at/double(of[p].size());for(int k:of[p])wide[p]=std::max(wide[p],norm(shapes[k].at-middle[p])+norm(shapes[k].half));}
  for(int k=0;k<int(shapes.size());k++){const auto& s=shapes[k];if(s.kind==Bulk::hollow)continue;const bool round=s.kind==Bulk::round;
   if(s.kind==Bulk::drawn){if(const auto* m=metal(k))points[k]=m->points;continue;}
   auto* into=&points[k];auto add=[&](V c){const V p=s.at+s.turn*c;V out;for(int o:of[s.piece])if(o!=k && shapes[o].kind<Bulk::hollow && depth(shapes[o],transpose(shapes[o].turn)*(p-shapes[o].at),out)>1e-3)return;
    // Where the same piece goes on beyond a face there is no corner.
    for(int i=0;i<3;i++){V d=c;double& x=(&d.x)[i];x+=x<0?-.002:.002;const V q=s.at+s.turn*d;for(int o:of[s.piece])if(o!=k && shapes[o].kind<Bulk::hollow && depth(shapes[o],transpose(shapes[o].turn)*(q-shapes[o].at),out)>-1e-4)return;}
    into->push_back(p);};
   const double e=round?.70710678:1.,z=round?s.half.x:s.half.z;
   for(int x:{-1,1})for(int y:{-1,1})for(int q:{-1,1})add({x*e*s.half.x,y*s.half.y,q*e*z});
   for(int q:{-1,1}){add({q*s.half.x,0,0});add({0,q*s.half.y,0});add({0,0,q*z});}
   into=&rims[k];const double h[3]={e*s.half.x,s.half.y,e*z};for(int i=0;i<3;i++)for(int a:{-1,1})for(int b:{-1,1}){const int j=(i+1)%3,l=(i+2)%3;const int n=std::min(80,int(2*h[i]/.03));for(int m=1;m<=n;m++){double x[3];x[i]=h[i]*(2.*m/(n+1)-1);x[j]=a*h[j];x[l]=b*h[l];add({x[0],x[1],x[2]});}}}
  tufts.resize(shapes.size());rim_tufts.resize(shapes.size());for(std::size_t k=0;k<shapes.size();k++){bind(points[k],tufts[k]);bind(rims[k],rim_tufts[k]);}
  enclose();
 }
 void bind(const std::vector<V>& from,std::vector<Tuft>& to)const{
  to.clear();for(int i=0;i<int(from.size());){int n=1;V sum=from[i];while(i+n<int(from.size()) && n<16 && norm(from[i+n]-from[i])<.15)sum+=from[i+n++];
   Tuft f{sum/n,0,i,n};for(int k=0;k<n;k++)f.r=std::max(f.r,norm(from[i+k]-f.at));to.push_back(f);i+=n;}}
 // How far a loose piece is from where it was, at most, anywhere on it.
 double astray(int n,V x,const Q& b)const{const auto& a=pieces[nodes[n]];
  return norm(a.x-x)+walks[n].size*2*std::sqrt((a.q.x-b.x)*(a.q.x-b.x)+(a.q.y-b.y)*(a.q.y-b.y)+(a.q.z-b.z)*(a.q.z-b.z));}
 // What stands wholly inside the solids of others, as built (a bearing cap between a head and its cover), meets nothing from outside as long as all of these are held on:
 // they are in the way, also while a joint of theirs slips or gives. What stands in the same housing meets it all the same.
 std::vector<std::vector<int>> shelter;std::vector<char> free_then;      // was it adrift when the pairs were chosen
 void enclose(){
  shelter.assign(pieces.size(),{});std::vector<double> bulk(pieces.size(),0);for(const auto& s:shapes)if(s.kind!=Bulk::hollow)bulk[s.piece]=std::max(bulk[s.piece],8*s.half.x*s.half.y*s.half.z);
  auto within=[&](int q,V x){for(int o:of[q])if(const auto& t=shapes[o];t.kind==Bulk::box || t.kind==Bulk::round){V out;if(depth(t,transpose(t.turn)*(x-t.at),out)>-.015)return true;}return false;};      // boxes and rounds stand for castings: no more exact than that
  for(int p=0;p<int(pieces.size());p++){if(of[p].empty())continue;
   std::vector<int> big;for(int q=0;q<int(pieces.size());q++)if(q!=p && !of[q].empty() && pieces[q].base==pieces[p].base && bulk[q]>bulk[p] && norm(middle[p]-middle[q])<=wide[q]+wide[p])big.push_back(q);
   std::sort(big.begin(),big.end(),[&](int x,int y){return bulk[x]>bulk[y];});
   std::vector<int> in;bool all=!big.empty();for(int k:of[p]){if(!all)break;if(shapes[k].kind==Bulk::drawn || points[k].empty()){all=false;break;}
    for(V x:points[k]){if(std::any_of(in.begin(),in.end(),[&](int q){return within(q,x);}))continue;const auto q=std::find_if(big.begin(),big.end(),[&](int y){return within(y,x);});if(q==big.end()){all=false;break;}in.push_back(*q);}}
   if(all)shelter[p]=in;}}
 bool held_on(int q)const{const auto& a=pieces[q];const auto& r=pieces[a.root];return a.there && !(r.node>=0 && r.adrift);}
 bool sheltered(int p,int from)const{const auto& in=shelter[p];if(in.empty() || !held_on(p))return false;const auto& his=shelter[from];
  for(int q:in)if(q==from || !held_on(q) || std::find(his.begin(),his.end(),q)!=his.end())return false;
  return true;}
 // Two pieces that could touch while each body stays within a few centimetres of where it is now.
 std::vector<std::uint64_t> next_to;                    // for each piece a bit for every other that it is already beside
 bool known(int p,int m)const{return next_to[std::size_t(p)*((pieces.size()+63)/64)+std::size_t(m/64)]>>(m%64)&1;}
 void know(int p,int m){const std::size_t row=(pieces.size()+63)/64;next_to[std::size_t(p)*row+std::size_t(m/64)]|=std::uint64_t(1)<<(m%64);next_to[std::size_t(m)*row+std::size_t(p/64)]|=std::uint64_t(1)<<(p%64);}
 void unknow(int p,int m){const std::size_t row=(pieces.size()+63)/64;next_to[std::size_t(p)*row+std::size_t(m/64)]&=~(std::uint64_t(1)<<(m%64));next_to[std::size_t(m)*row+std::size_t(p/64)]&=~(std::uint64_t(1)<<(p%64));}
 // The middle of the ball round each piece, as it stands; the same side by side for a first look at all of them, on base -1 what meets nothing.
 std::vector<V> heart;std::array<std::vector<float>,4> ball;std::vector<int> on_base;double widest=0;
 void hearts(){
  const std::size_t all=pieces.size();heart.resize(all);for(auto& x:ball)x.assign(all,0);on_base.assign(all,-1);widest=0;for(const auto& w:walks)widest=std::max(widest,w.round);
  for(std::size_t p=0;p<all;p++)if(pieces[p].there && !of[p].empty()){const V c=heart[p]=place(int(p),middle[p]);ball[0][p]=float(c.x);ball[1][p]=float(c.y);ball[2][p]=float(c.z);ball[3][p]=float(wide[p]);on_base[p]=pieces[p].base;}}
 // Everything that is near piece p, or only what is on one base.
 void seek(int p,int only=-1,std::vector<int>* to=nullptr){
  const int all=int(pieces.size()),mine=pieces[p].base,k=node(p);static thread_local std::vector<std::int32_t> may_;may_.resize(std::size_t(all)+8);std::int32_t* may=may_.data();
  for(int b:{mine,!between.open?-1:mine==between.one?between.two:mine==between.two?between.one:-1}){if(b<0 || (only>=0 && b!=only))continue;
   const bool there=b!=mine;const V c=!there?heart[p]:mine==between.one?between.turn*heart[p]+between.zero:transpose(between.turn)*(heart[p]-between.zero);
   const float x=float(c.x),y=float(c.y),z=float(c.z),r=float(wide[p]+2*((k<0?0.:walks[k].round)+widest+(there?round:0.)))+1e-3f;
   const float *X=ball[0].data(),*Y=ball[1].data(),*Z=ball[2].data(),*W=ball[3].data();const int* B=on_base.data();
   for(int m=0;m<all;m++){const float u=X[m]-x,v=Y[m]-y,w=Z[m]-z,far=W[m]+r;may[m]=(u*u+v*v+w*w<=far*far)&(B[m]==b);}
   for(int m=0;m<all;m++)if(may[m]){if(to)to->push_back(m);else beside(p,m);}}}
 // How far a body goes before it looks round again: 4 cm, or as far as it gets in 4 ms, but no more than 15 cm. Neighbours are those that the two may reach in that time,
 // from wherever in that room either is now.
 static constexpr double round=.04;double round_of(int n)const{const auto& p=pieces[nodes[n]];return std::clamp(.004*(norm(p.v)+norm(p.w)*walks[n].size),round,.15);}
 double reach(int p,int m)const{const int a=node(p),b=node(m);return wide[p]+wide[m]+2*((a<0?0.:walks[a].round)+(b<0?0.:walks[b].round)+(across(p,m)?round:0.));}
 void beside(int p,int m){
  if(of[m].empty() || !pieces[m].there || pieces[m].root==pieces[p].root || !meet_there(p,m))return;
  const V d=over(p,m,heart[p])-heart[m];const double far=reach(p,m);if(dot(d,d)>far*far || known(p,m) || sheltered(m,p) || sheltered(p,m))return;
  int k=int(besides.size());if(holes.empty()){besides.emplace_back();ends.push_back({p,m,-1,0,0});}else{k=holes.back();holes.pop_back();ends[k]={p,m,-1,0,0};}
  know(p,m);auto& q=besides[k];q.p=p;q.m=m;q.due=std::max(0.,norm(d)-wide[p]-wide[m]);join(k);
 }
 // Puts a neighbourhood to the couple of its two bodies; its way goes on.
 void join(int k){
  auto& q=besides[k];const int n=int(nodes.size()),x=node(q.p),y=node(q.m);const bool two=across(q.p,q.m),turned=two?pieces[q.p].base!=between.one:x<y;const int a=turned?y:x,b=turned?x:y;
  int& c=two?crossed[std::size_t(a+1)*(n+1)+b+1]:coupled[std::size_t(a)*(n+1)+b+1];
  if(c<0){if(spare_couples.empty()){c=int(couples.size());couples.emplace_back();}else{c=spare_couples.back();spare_couples.pop_back();}
   auto& t=couples[c];t=Couple{a,b};t.apart=two;t.one=a<0?-1:nodes[a];t.two=b<0?-1:nodes[b];t.due=1e30;t.stride=pace(t);}
  auto& t=couples[c];q.zero-=t.went;q.couple=c;t.count++;
  if(t.first<0 || bunches[t.first].count>=24){int g=int(bunches.size());if(spare_bunches.empty())bunches.push_back({});else{g=spare_bunches.back();spare_bunches.pop_back();bunches[g]={};}bunches[g].next=t.first;t.first=g;}
  q.bunch=t.first;auto& g=bunches[t.first];ends[k].next=g.first;ends[k].due=q.due-q.zero;g.first=k;g.count++;g.due=std::min(g.due,ends[k].due);t.due=std::min(t.due,g.due);
 }
 void part_from(int k){                                 // out of its couple, with the way that it has gone
  auto& q=besides[k];if(q.couple<0)return;
  auto& t=couples[q.couple];auto& g=bunches[q.bunch];q.zero+=t.went;int* at=&g.first;while(*at!=k)at=&ends[*at].next;
  *at=ends[k].next;g.count--;t.count--;q.couple=q.bunch=-1;}
 void bury(int k){part_from(k);unknow(besides[k].p,besides[k].m);besides[k]=Beside{};ends[k]={int(pieces.size()),int(pieces.size()),-1,0,0};holes.push_back(k);}
 bool strangers(const Beside& q)const{return pieces[q.p].root!=pieces[q.m].root && meet_there(q.p,q.m) && (node(q.p)>=0 || node(q.m)>=0 || across(q.p,q.m));}      // on two bodies, one of them loose
 // No point of body a that is also near body b goes faster against it than this, m/s.
 double pace(const Couple& c)const{
  if(!c.apart)return pace(c.a,c.b);
  const auto* p=c.a<0?nullptr:&pieces[nodes[c.a]];const auto* q=c.b<0?nullptr:&pieces[nodes[c.b]];const V at=p?between.turn*(p->c+p->x)+between.zero:between.at;
  V v=between.v+cross(between.w,at-between.at),w=between.w;if(p){v+=between.turn*p->v;w+=between.turn*p->w;}
  if(q){v=v-q->v-cross(q->w,at-q->c-q->x);w=w-q->w;}
  const double large=p?walks[c.a].size:between.size;if(!q || walks[c.b].size>=large)return norm(v)+norm(w)*(large+.01);
  return norm(v+cross(w,q->c+q->x-at))+norm(w)*(walks[c.b].size+.01);}      // near the smaller one that is as far as it goes
 double pace(int a,int b)const{
  const auto& p=pieces[nodes[a]];if(b<0)return norm(p.v)+norm(p.w)*(walks[a].size+.01);
  const auto& q=pieces[nodes[b]];if(walks[b].size<walks[a].size)return norm(q.v-p.v-cross(p.w,q.c+q.x-p.c-p.x))+norm(p.w-q.w)*(walks[b].size+.01);
  return norm(p.v-q.v-cross(q.w,p.c+p.x-q.c-q.x))+norm(p.w-q.w)*(walks[a].size+.01);}
 // The shapes of the two that are within a quarter of a metre; those that were already are left as they are.
 void compare(Beside& q,double went){
  q.looked=went;const std::size_t had=q.pairs.size();
  auto add=[&](int k,int o){if(points[k].empty())return;for(std::size_t i=0;i<had;i++)if(q.pairs[i].shape==k && q.pairs[i].host==o)return;Pair x{k,o};q.pairs.push_back(x);};
  const V there=place(q.m,middle[q.m]);
  for(int k:of[q.p]){const V at=over(q.p,q.m,place(q.p,shapes[k].at));const double r=norm(shapes[k].half)+.25;if(norm(at-there)>r+wide[q.m])continue;
   for(int o:of[q.m]){if(!meets(k,o) || norm(at-place(q.m,shapes[o].at))>r+norm(shapes[o].half))continue;
    add(k,o);add(o,k);}}      // the corners of what is held poke into what is loose as well
  q.away=norm(over(q.p,q.m,place(q.p,middle[q.p]))-there)>reach(q.p,q.m)+.2;      // so far that it may be left out until one of them looks round and finds the other again
 }
 // After plan(): only a piece that has come free, has come to rest or sits on another body than before looks for neighbours afresh, and only pieces that move
 // against each other are asked. Two pieces that come to sit on the same body rest with their points, the way they have gone and their dents until one of them goes again.
 std::vector<int> rode;std::vector<int> stood_at;        // the body on which each piece rode when the pairs were chosen (-1: not there, -2: held, -3: look again), and the number of that body
 void forget(int p){if(p<int(rode.size()))rode[p]=-3;}      // it was put here from elsewhere
 std::vector<double> leapt;                             // m that each piece was set back at once, when it came to rest, since the pairs were chosen: a way like any other
 void meet(){
  met=true;const std::size_t n=nodes.size(),all=pieces.size();if(all)needs(0,0);
  if(points.size()!=shapes.size() || of.size()!=all){survey();rode.clear();}
  know_metals();                                        // survey() forgets them
  if(rode.size()!=all){rode.assign(all,-3);stood_at.assign(all,-1);leapt.assign(all,0);besides.clear();ends.clear();couples.clear();bunches.clear();walks.clear();for(auto* x:{&holes,&spare_couples,&spare_bunches,&leaving})x->clear();next_to.assign(all*((all+63)/64),0);}
  static thread_local std::vector<char> fresh;static thread_local std::vector<int> changed,now;fresh.assign(all+1,0);changed.clear();now.resize(all);
  for(std::size_t p=0;p<all;p++){const auto& a=pieces[p];now[p]=!a.there?-1:pieces[a.root].node>=0?a.root:-2;fresh[p]=now[p]!=rode[p] || (now[p]>=0 && rode[now[p]]!=now[p]);if(fresh[p] && a.there && !of[p].empty())changed.push_back(int(p));}
  static thread_local std::vector<char> bared,bare;bared.assign(all,0);bare.assign(all,0);free_then.resize(all,0);for(std::size_t q=0;q<all;q++)if(const char off=!held_on(int(q));off!=free_then[q]){free_then[q]=off;bared[q]=1;}
  for(std::size_t p=0;p<all;p++)if(!fresh[p] && pieces[p].there && !of[p].empty() && (bared[p] || std::any_of(shelter[p].begin(),shelter[p].end(),[&](int q){return bared[q] || fresh[q];}))){changed.push_back(int(p));bare[p]=1;}      // it may stand bare now
  static thread_local std::vector<Walk> before;before.swap(walks);walks.assign(n,{});
  for(std::size_t k=0;k<n;k++){const int p=nodes[k];auto& w=walks[k];if(!fresh[p])w=before[std::size_t(stood_at[p])];else{w.home=pieces[p].x;w.home_turned=pieces[p].q;}w.size=0;if(fresh[p]){w.anchor=pieces[p].x;w.laid=pieces[p].q;}}
  dozing.assign(n,0);
  for(const auto& s:shapes)if(const int k=node(s.piece);pieces[s.piece].there && k>=0)walks[k].size=std::max(walks[k].size,norm(s.at-pieces[pieces[s.piece].root].c)+norm(s.half));
  for(std::size_t k=0;k<n;k++)if(fresh[nodes[k]])walks[k].round=round_of(int(k));
  // Only what has to do with a piece that has changed bodies is sorted anew.
  for(int k:leaving)if(ends[k].p<int(all) && besides[k].away)bury(k);
  leaving.clear();long gone=0;for(const auto& t:ties)gone+=t.gone;
  if(gone!=rings){rings=gone;for(auto& q:besides)if(q.ringed){q.ringed=false;for(auto& x:q.pairs)if(x.ringed){x.ringed=x.opened=false;x.due=q.due=0;}
   if(q.couple>=0){auto& t=couples[q.couple];auto& g=bunches[q.bunch];g.due=std::min(g.due,ends[&q-besides.data()].due=q.due-q.zero);t.due=std::min(t.due,g.due);}}}      // the ring may have gone
  static thread_local std::vector<int> moved;moved.clear();
  for(int k=0;k<int(ends.size());k++)if(fresh[ends[k].p]|fresh[ends[k].m]){auto& q=besides[k];if(rode[q.p]==-3 || rode[q.m]==-3 || !pieces[q.p].there || !pieces[q.m].there){bury(k);continue;}
   part_from(k);q.felt_at=0;q.zero+=leapt[q.p]+leapt[q.m];moved.push_back(k);}
  coupled.assign(n*(n+1),-1);crossed.assign(between.open?(n+1)*(n+1):0,-1);
  for(int c=0;c<int(couples.size());c++){auto& t=couples[c];if(t.count==0){if(t.a==-2)continue;
    for(int g=t.first;g>=0;g=bunches[g].next)spare_bunches.push_back(g);
    t=Couple{-2,-2};spare_couples.push_back(c);continue;}
   t.a=t.one<0?-1:pieces[t.one].node;t.b=t.two<0?-1:pieces[t.two].node;if(!t.apart && t.a<t.b){std::swap(t.a,t.b);std::swap(t.one,t.two);}
   t.stride=pace(t);(t.apart?crossed[std::size_t(t.a+1)*(n+1)+t.b+1]:coupled[std::size_t(t.a)*(n+1)+t.b+1])=c;}
  leapt.assign(all,0);
  for(int k:moved)if(strangers(besides[k]))join(k);
  hearts();
  for(int p=0;p<int(all);p++)if(pieces[p].there && !of[p].empty() && node(p)>=0){if(fresh[p] || bare[p])seek(p);else for(int m:changed)beside(p,m);}
  if(between.open)look_across(&fresh,&bare);
  rode=now;for(std::size_t p=0;p<all;p++)stood_at[p]=now[p]>=0?pieces[now[p]].node:-1;
 }
 // What rides on the two bases looks for neighbours on the other: `fresh`, only what has changed since; all of it when they have gone that far against each other.
 void look_across(const std::vector<char>* fresh,const std::vector<char>* bare=nullptr){
  auto& g=between;const bool all=!fresh || g.size<=0;if(all){g.home=g.zero;g.home_turned=g.turn;g.size=0;
   for(const auto& s:shapes)if(const auto& p=pieces[s.piece];p.there && p.base==g.one && node(s.piece)<0)g.size=std::max(g.size,norm(s.at-bases[g.one].at)+norm(s.half));}
  static thread_local std::vector<int> ones,twos;ones.clear();twos.clear();for(int p=0;p<int(pieces.size());p++)if(pieces[p].there && !of[p].empty()){if(pieces[p].base==g.one)ones.push_back(p);else if(pieces[p].base==g.two)twos.push_back(p);}
  auto look=[&](int p){return all || (*fresh)[p] || (bare && (*bare)[p]);};
  for(int p:ones)if(look(p))seek(p,g.two);
  if(!all)for(int m:twos)if(look(m))for(int p:ones)if(!look(p))beside(p,m);
 }
 double gone_across()const{const auto& g=between;const V c=bases[g.one].at;const M& a=g.turn;const M& b=g.home_turned;
  return norm(a*c+g.zero-b*c-g.home)+g.size*std::sqrt(dot(a.x-b.x,a.x-b.x)+dot(a.y-b.y,a.y-b.y)+dot(a.z-b.z,a.z-b.z));}
 // Whoever moves the bases says whether they are apart and how they stand.
 void part(bool open,M turn,V zero,V v,V w,V at){
  auto& g=between;if(open!=g.open){g.open=open;g.size=0;planned=false;rode.clear();}
  g.turn=turn;g.zero=zero;g.v=v;g.w=w;g.at=at;}
 void keep_up(){                                         // the bodies that have gone far enough look round again
  know_metals();                                        // a world that was just loaded has none
  bool sought=false;if(between.open && gone_across()>round){sought=true;hearts();look_across(nullptr);}
  static thread_local std::vector<int> far_;auto& far=far_;far.clear();static thread_local std::vector<char> goes;goes.assign(nodes.size(),0);
  for(int n=0;n<int(nodes.size());n++)if(auto& w=walks[n];astray(n,w.home,w.home_turned)>w.round){goes[n]=1;const int root=nodes[n];w.home=pieces[root].x;w.home_turned=pieces[root].q;w.round=round_of(n);}
  for(int p=0;p<int(pieces.size());p++)if(pieces[p].there && !of[p].empty())if(const int n=node(p);n>=0 && goes[n])far.push_back(p);
  if(far.empty())return;
  if(!sought)hearts();
  // Who may be near is looked up side by side, and noted in the order of the pieces.
  static thread_local std::vector<std::vector<int>> hits_;auto& found=hits_;if(found.size()<far.size())found.resize(far.size());
  crew().run(int(far.size()),4,[&](int i){auto& out=found[i];out.clear();seek(far[i],-1,&out);});
  for(std::size_t i=0;i<far.size();i++)for(int m:found[i])beside(far[i],m);
 }
 // Whether p was put on q, or on something that was; nothing moves here, so it holds asleep and awake.
 bool sits_on(int p,int q)const{
  static thread_local std::vector<int> down;down={p};
  for(std::size_t k=0;k<down.size() && k<64;k++){const int x=down[k];if(x==q && k>0)return true;auto to=[&](int y){if(y>=0 && y!=x && std::find(down.begin(),down.end(),y)==down.end())down.push_back(y);};
   to(pieces[x].lies);for(int i:own[x])to(screws[i].host);for(int i:hung[x])to(ties[i].a);}
  return false;
 }
 bool inside(int k,int o)const{const auto& t=shapes[o];V out;if(t.kind!=Bulk::hollow)for(V p:points[k])if(depth(t,transpose(t.turn)*(p-t.at),out)>=.01)return true;return false;}
 // Whether point p, as built, cannot go a way because shape o is there: way(p,s) is where it is after s metres. A way may bend a little: what is only free on a
 // line and not a centimetre beside it is not free.
 template<class Way> bool blocked(int o,V p,Way way){const auto& t=shapes[o];constexpr double past=.5,step=.02;
  const V go=way(p,step)-p;if(!(dot(go,go)>1e-12))return false;
  const V off=unit(go),e1=side_of(off),e2=cross(off,e1);V x,n;
  if(t.kind==Bulk::drawn){const auto* m=metal(o);if(!m || m->far(p)>past)return false;
   for(V e:{V{},e1,-e1,e2,-e2}){V a=p+e*.01;if(dot(e,e)>0 && m->crossing(p,a,x,n))continue;
    for(double s=step;s<=past;s+=step){const V b=way(p+e*.01,s);if(m->crossing(a,b,x,n))return true;a=b;}}
   return false;}
  const M in=transpose(t.turn);if(norm(p-t.at)>norm(t.half)+past)return false;auto deep=[&](V q){return depth(t,in*(q-t.at),n);};const double now=std::max(0.,deep(p))+std::min(.005,.5*std::min({t.half.x,t.half.y,t.half.z}));
  for(V e:{V{},e1,-e1,e2,-e2}){if(dot(e,e)>0 && std::max({deep(p+e*.003),deep(p+e*.006),deep(p+e*.01)})>0)continue;for(double s=.004;s<past;s+=.004)if(deep(way(p+e*.01,s))>now)return true;}
  return false;}
 bool needs(int p,int q){                              // whether p was put on q, or on something that was
  const std::size_t n=pieces.size(),row=(n+63)/64;
  if(under_all.size()!=n*row || under_of!=stack.size()){under_all.assign(n*row,0);under_of=stack.size();std::vector<int> down;std::vector<std::vector<int>> on(n);for(const auto& x:stack)on[x[0]].push_back(x[1]);
   for(int a=0;a<int(n);a++){down={a};auto* bits=&under_all[std::size_t(a)*row];for(std::size_t k=0;k<down.size();k++)for(int x:on[down[k]])if(!(bits[x/64]>>(x%64)&1)){bits[x/64]|=std::uint64_t(1)<<(x%64);if(x!=a)down.push_back(x);}}}
  return under_all[std::size_t(p)*row+std::size_t(q/64)]>>(q%64)&1;}
 std::vector<std::uint64_t> under_all;std::size_t under_of=0;      // for each piece a bit for every other that it was put on
 // Every piece can be taken off on its way, by itself or with the one that it alone sits on, past all that does not sit on it. One that sits on a pin can turn
 // about it, to that side. Where a drawing lets sheets run through each other so that they would hook, it is wrong, and says nothing: such a point does not
 // touch. Asked when a point p of shape k comes to touch shape o.
 bool hooks(int k,int o,V p){
  const auto& s=shapes[k];const auto& t=shapes[o];if(s.kind!=Bulk::drawn && t.kind!=Bulk::drawn)return false;
  for(int turn:{0,1}){const int y=turn?s.piece:t.piece;const double sign=turn?-1:1;      // the point goes, or the shape leaves it behind
   for(int c=turn?t.piece:s.piece,far=0;c>=0 && c!=y && !needs(y,c) && far<8;far++){const V w=pieces[c].leaves*sign;
    if(dot(w,w)>0){if(blocked(o,p,[&](V a,double x){return a+w*x;}))return true;
     for(int i:hung[c]){const auto& pin=ties[i];if(pin.kind!=Tie::ring || pin.rod<=0 || pin.open)continue;
      const V r=pieces[c].centre-pin.at,axis=pin.axis*(dot(cross(pin.axis,r),pieces[c].leaves)<0?-1.:1.);const V d=p-pin.at;const double arm=norm(d-axis*dot(d,axis));
      if(arm>.01 && blocked(o,p,[&](V a,double x){const V q=a-pin.at;const double g=sign*x/arm;return pin.at+q*std::cos(g)+cross(axis,q)*std::sin(g)+axis*(dot(axis,q)*(1-std::cos(g)));}))return true;
      break;}}
    int next=-1,all=0;for(const auto& q:stack)if(q[0]==c){next=q[1];all++;}c=all==1?next:-1;}}
  return false;}
 // No point of shape k is nearer than this to shape o as they stand. Far apart it is a rough answer, soon given.
 double clearance(int k,int o){
  const auto& s=shapes[k];const auto& t=shapes[o];const V at=over(s.piece,t.piece,place(s.piece,s.at)),to=place(t.piece,t.at);const double r=norm(s.half),l=norm(t.half);double least=norm(at-to)-r-l;
  const auto* own=metal(k);const auto* other=metal(o);if(other)least=std::max(least,other->far(built(t.piece,at))-r);
  if(own)least=std::max(least,own->far(built(s.piece,over(t.piece,s.piece,to)))-l);
  if(least>.02)return least;
  const Passage to_other=passage_to(s.piece,t.piece);const M turn=other?to_other.turn:transpose(t.turn)*to_other.turn;const V move=other?to_other.move:transpose(t.turn)*(to_other.move-t.at);      // from the axes of the one into those of the other
  double near=1e30;auto ask=[&](const Tuft& f){const V q=turn*f.at+move;double d;if(other)d=other->far(q);else{V out;d=-depth(t,q,out);}near=std::min(near,d-f.r);};
  for(const auto& f:tufts[k]){ask(f);if(near<=.02)return near;}
  if(other)for(const auto& f:rim_tufts[k]){ask(f);if(near<=.02)return near;}
  return near;}
 // From the axes in which piece p was built to those of piece m, as they stand.
 struct Passage {M turn{};V move{};V operator()(V p)const{return turn*p+move;}};
 Passage passage_to(int p,int m)const{const auto& a=pieces[pieces[p].root];const auto& b=pieces[pieces[m].root];M R=a.node<0?M{}:a.R;if(across(p,m))R=(pieces[p].base==between.one?between.turn:transpose(between.turn))*R;
  Passage o;o.turn=b.node<0?R:transpose(b.R)*R;o.move=built(m,over(p,m,place(p,V{})));return o;}
 // Which side of the metal a point is on it knows from how it was built, or from where it is when it has gone a way since. A corner that is drawn through a
 // sheet, up to a centimetre, belongs to the side of the rest of its shape and may stay as deep as it is. Drawn farther through, it says nothing: false.
 bool begin(const Pair& q,Hit& x,V now){
  x.begun=true;const auto& s=shapes[q.shape];const auto* m=metal(q.host);const V p=x.point;V at,out,from=norm(now-p)<.02?p:now;const bool near=from.x==p.x && from.y==p.y && from.z==p.z;
  if(s.kind!=Bulk::drawn && m->far(from)==0 && m->crossing(s.at+(from-p),from,at,out)){const double deep=dot(at-from,out);const auto n=m->near(from);if(n.d>.01 || deep>.02 || (near && sits_on(shapes[q.host].piece,s.piece)))return false;
   x.allow+=std::max(0.,deep);x.via=1;x.on=at;x.side=out;from=from+out*(std::max(0.,deep)+2e-5);}
  x.from=from;return true;}
 // A pair, the first time that it comes close. Shapes that already overlap as built may do so as far as that; where they overlap by more than a centimetre
 // they are too coarse to say anything. Its points stand in tufts, and each of these only unfolds when it comes near.
 void open(Beside& two,Pair& q){auto& patches=two.patches;
  const auto& s=shapes[q.shape];const auto& t=shapes[q.host];q.opened=true;q.first=int(patches.size());q.count=0;V out;
  for(const auto& x:ties)if((x.kind==Tie::ring || x.kind==Tie::bore) && !x.gone && ((x.a==s.piece && x.b==t.piece) || (x.a==t.piece && x.b==s.piece))){q.ringed=true;return;}      // the ring on its rod is where these two meet
  if(t.kind==Bulk::hollow){if(pieces[s.piece].within!=t.piece)return;
   for(V p:points[q.shape])if(depth(t,transpose(t.turn)*(p-t.at),out)<0)return;}
  else if(t.kind==Bulk::drawn){if(!metal(q.host))return;}
  // Parts do not overlap, only their shapes do. A piece lies with its corners on what it was put on, up to a centimetre in; the corners of what bears it say nothing
  // there. Two that have nothing to do with each other and whose shapes stand in each other's place by more than that are too coarse to say anything.
  else if(!sits_on(s.piece,t.piece) && (inside(q.shape,q.host) || inside(q.host,q.shape)))return;
  for(int k=0;k<int(tufts[q.shape].size());k++)patches.push_back({k,false});
  if(t.kind==Bulk::drawn)for(int k=0;k<int(rim_tufts[q.shape].size());k++)patches.push_back({k,true});
  q.count=int(patches.size())-q.first;
 }
 const Tuft& tuft(const Pair& q,const Patch& x)const{return (x.rim?rim_tufts:tufts)[q.shape][x.tuft];}
 // No point of the tuft is nearer to the host than this.
 double clearance(int o,const Tuft& f,const Passage& to){
  const auto& t=shapes[o];const V at=to(f.at);if(t.kind==Bulk::drawn)return metal(o)->far(at)-f.r;
  V out;const double d=depth(t,transpose(t.turn)*(at-t.at),out);return (t.kind==Bulk::hollow?d:-d)-f.r;}
 void unfold(Beside& two,const Pair& q,Patch& x,const Passage& to,double went){auto& hits=two.hits;auto& dues=two.dues;
  const auto& s=shapes[q.shape];const auto& t=shapes[q.host];const auto& f=tuft(q,x);const V* p=&(x.rim?rims:points)[q.shape][f.from];x.first=int(hits.size());
  if(t.kind==Bulk::hollow)for(int i=0;i<f.n;i++){hits.push_back({p[i],.0005});dues.push_back(0);}
  else if(t.kind==Bulk::drawn){const auto* m=metal(q.host);for(int i=0;i<f.n;i++){Hit h{p[i],.0005};h.begun=false;hits.push_back(h);dues.push_back(went+m->far(to(p[i])));}}
  else{const bool bears=sits_on(t.piece,s.piece);const M back=transpose(t.turn);V out;
   for(int i=0;i<f.n;i++){const double built=depth(t,back*(p[i]-t.at),out);if(built>=(bears?0.:.01))continue;const double now=depth(t,back*(to(p[i])-t.at),out);if(s.kind==Bulk::drawn && now<-.35)continue;
    hits.push_back({p[i],std::max({0.,built,now-.006})+.0005});dues.push_back(went+std::max(0.,-now));}}      // what is deeper than that already has its dent
  x.count=int(hits.size())-x.first;
 }
 // For checks: what has gone out through something that still sits where it was built. The way of its centre since then, as straight as it can be, leads through
 // the face of the other. A piece that went round an edge is named as well; whoever asks looks where it is.
 std::vector<std::array<int,2>> passed(){
  std::vector<std::array<int,2>> all;V out;
  for(int p=0;p<int(pieces.size());p++)if(pieces[p].there && !of[p].empty() && (node(p)>=0 || (between.open && pieces[p].base==between.one)))for(int k=0;k<int(shapes.size());k++){
   const auto& t=shapes[k];const int m=t.piece;if(!pieces[m].there || node(m)>=0 || !meet_there(p,m) || (!across(p,m) && node(p)<0))continue;
   const V a=middle[p],b=over(p,m,place(p,a));bool through=false;if(norm(b-a)<.02)continue;
   if(t.kind==Bulk::drawn){V at;through=metal(k)->crossing(a,b,at,out);}
   else if(t.kind!=Bulk::hollow && drawn[m]<0){const M back=transpose(t.turn);const int n=std::max(4,int(norm(b-a)/.01));if(depth(t,back*(a-t.at),out)<0 && depth(t,back*(b-t.at),out)<0)for(int j=1;j<n && !through;j++)through=depth(t,back*(a+(b-a)*(double(j)/n)-t.at),out)>.005;}
   if(through && (all.empty() || all.back()[0]!=p || all.back()[1]!=m))all.push_back({p,m});}
  return all;}
 // Which points of loose pieces come near the ground: afresh for a body that is new, has gone five centimetres or was not looked at for .05 s.
 void scan(){
  static thread_local std::vector<char> again;again.assign(nodes.size(),0);bool any=false;
  for(int k=0;k<int(nodes.size());k++){auto& w=walks[k];if((clock-w.looked<=.05 || (w.dozes && w.looked>-1e29)) && astray(k,w.was,w.was_turned)<=.05)continue;any=true;again[k]=1;w.looked=clock;w.was=pieces[nodes[k]].x;w.was_turned=pieces[nodes[k]].q;}
  static thread_local std::vector<Low> last;last.clear();std::size_t kept=0;
  for(const auto& q:low){const auto& a=pieces[q.piece];const int k=a.there && a.root>=0?node(q.piece):-1;if(k>=0 && !again[k]){low[kept]=q;low[kept++].node=k;}else last.push_back(q);}      // a body that comes to rest and goes again finds its dents by the clock of its walk
  low.resize(kept);if(!any || !ground)return;
  if(points.size()!=shapes.size())survey();
  static thread_local std::vector<int> down_;auto& down=down_;down.clear();static thread_local std::vector<std::vector<Low>> found_;auto& found=found_;
  for(int k=0;k<int(shapes.size());k++){const auto& s=shapes[k];if(points[k].empty() || s.kind==Bulk::drawn || !pieces[s.piece].there)continue;const int n=node(s.piece);if(n>=0 && again[n])down.push_back(k);}
  found.resize(down.size());const auto& before=last;
  crew().run(int(down.size()),4,[&](int i){const int k=down[i];const auto& s=shapes[k];const int n=node(s.piece);auto& out=found[i];out.clear();const int b=pieces[s.piece].base;const V c=place(s.piece,s.at);const double r=norm(s.half)+.2;
   if(above && above(b,c)*.7>r)return;                 // no slope here is steeper than 45 degrees
   const auto g=ground(b,c);if(dot(c-g.at,g.up)>r)return;
   const bool landed=pieces[pieces[s.piece].root].landed;int key=k*100;
   for(V p:points[k]){key++;const V q=place(s.piece,p);const auto under=ground(b,q);const double over=dot(q-under.at,under.up);if(over>=.1)continue;
    double deep=landed?0:std::max(0.,-over);if(landed)for(const auto& o:before)if(o.key==key)deep=o.deep;
    out.push_back({n,s.piece,p,-1,key,deep});}});
  for(const auto& q:found)low.insert(low.end(),q.begin(),q.end());
  for(int k=0;k<int(nodes.size());k++)if(again[k])pieces[nodes[k]].landed=true;
 }
 double local(const Bulk& t,V p,V& out)const{const auto& r=pieces[pieces[t.piece].root];V q=r.node<0?p:r.c+transpose(r.R)*(p-r.c-r.x);const double d=depth(t,transpose(t.turn)*(q-t.at),out);out=t.turn*out;if(r.node>=0)out=r.R*out;return d;}
 // Do the loose pieces wake a tight one? Called with fresh accelerations of the bases.
 bool wake(){
  static thread_local std::vector<int> now;bool any=false;
  for(int b=0;b<6;b++){const auto& a=bases[b];const double g=norm(a.a)+norm(a.hum)+norm(a.alpha);if(g<=a.free)continue;const double now6[6]={std::abs(a.a.x)+std::abs(a.hum.x),std::abs(a.a.y)+std::abs(a.hum.y),std::abs(a.a.z)+std::abs(a.hum.z),std::abs(a.alpha.x),std::abs(a.alpha.y),std::abs(a.alpha.z)};
   now.clear();for(auto& w:weak[b]){if(w.at>=g)break;double all=0;for(int k=0;k<6;k++)all+=w.per[k]*now6[k];if(all>=1)now.push_back(w.piece);}      // sharing the load anew sorts `weak` again
   for(int p:now)if(!pieces[p].loose && gives(p)){release(p);any=true;}}
  return any;
 }
 std::vector<int> strays;                              // what is gone, moves, or has come to rest away from its place
 std::vector<int> heard;                               // signals that push on something; the others say nothing to a screw
 long steps=0;                                          // since the signals last changed
 void tally(){for(int i:heard){auto& q=signals[i];q.sum+=q.last*steps;q.square+=q.last*q.last*steps;}steps=0;}
 std::size_t heard_of=~std::size_t(0);
 void hear(){heard_of=pushes.size();heard.clear();for(int i=0;i<int(signals.size());i++)if(std::any_of(pushes.begin(),pushes.end(),[&](const Push& x){return x.signal==i;}))heard.push_back(i);}
 void count(double h,bool changed=true){                // what the bases feel, for rest(); `changed`: the signals are new
  const double per=1/h;for(auto& b:bases){const double now[6]={b.a.x,b.a.y,b.a.z,b.alpha.x,b.alpha.y,b.alpha.z};
   for(int k=0;k<6;k++){const double r=(now[k]-b.last[k])*per;b.sum[k]+=now[k];b.square[k]+=now[k]*now[k];b.rate[k]+=r*r;b.last[k]=now[k];}b.n++;}
  if(changed){for(int i:heard){auto& q=signals[i];const double r=(q.mean-q.last)*per;q.sum+=q.last*steps;q.square+=q.last*q.last*steps;q.rate+=r*r;q.last=q.mean;}steps=0;}
  steps++;
 }
 // What loose pieces, blows and the wind do to a tight one goes through its screws to its host, and on from there, in the same step. `burden` holds the force on
 // each piece and its moment about the origin, in the axes of the base; `laden` the pieces that have one.
 struct Burden {V f{},m{};bool on=false;};std::vector<Burden> burden;std::vector<int> laden,rank;
 struct Touch {int b,a,from,to;};std::vector<Touch> touches;      // rows of `lines` that act on a piece which is not itself the root of its body
 bool passes(int p)const{const auto& a=pieces[p];return a.there && !a.fixed && !a.loose;}
 void press(int p,V f,V m){if(!passes(p))return;if(burden.size()!=pieces.size())burden.assign(pieces.size(),{});auto& q=burden[p];if(!q.on){q={{},{},true};laden.push_back(p);}q.f+=f;q.m+=m;}
 void press_at(int p,V at,V f){press(p,f,cross(at,f));}
 // The shares of a force f and a moment m about the centre of tight piece p, in its axes as built: on(screw, axial, tilt, twist, side, lean) and pin(tie, force).
 template<class On,class Pin,class Nip> bool split(int p,V f,V m,On on,Pin pin,Nip pinch)const{
  const auto& a=pieces[p];double K[6][6]{},u[1][6]={{f.x,f.y,f.z,m.x,m.y,m.z}};if(!stiffness(p,K) || !solve6(K,u,1))return false;
  const V d{u[0][0],u[0][1],u[0][2]},t{u[0][3],u[0][4],u[0][5]};
  for(int i:own[p]){const auto& s=screws[i];if(!clamps(s) || !pieces[s.host].there)continue;const Springs q(*this,s);const V move=d+cross(t,s.at-a.centre),lean=t*q.lean;const double z=dot(move,s.axis),turn=dot(lean,s.axis);
   const V side=(move-s.axis*z)*q.t;on(i,z*q.n,norm(lean-s.axis*turn)/s.face(),std::abs(turn)/s.face(),side,lean);}
  for(int i:knot[p]){const auto& s=ties[i];if(s.gone || s.kind!=Tie::ring || !pieces[s.a].there)continue;V move=d+cross(t,s.at-a.centre);if(s.open)move=move-s.axis*dot(move,s.axis);pin(i,move*s.rate);}
  for(const auto& g:nip[p])if(nips(g)){const auto& s=screws[g.screw];const Springs q(*this,s);const V move=d+cross(t,s.at-a.centre);const double z=dot(move,s.axis);pinch(g,(move-s.axis*z)*q.t+s.axis*(z*q.n),t*q.lean);}
  return true;
 }
 // Tight piece p under a force besides what its base does to it. A blow counts when it is over: it wears out the shanks, and slides the faces to and fro under the
 // heads as far as they spring. False: its screws let go.
 // `asked`: only the question, nothing wears.
 bool stands_up(int p,V f,V m,const Base& b,double g,bool only_asked=false){
  double most=0;bool gone=false;
  split(p,f,m,[&](int i,double axial,double tilt,double twist,V side,V){auto& s=screws[i];const double mu=hold(i),across=norm(side)+twist;most=std::max(most,(across+mu*(1-s.phi)*(std::max(0.,axial)+tilt))/(mu*s.clamp));if(only_asked)return;
   const double wave=s.shank(std::abs(axial)+tilt)-s.clamp;s.peak=std::max(s.peak,wave);s.sway=std::max(s.sway,across);
   if(wave<.25*s.peak){s.used+=life_used(.5*s.peak/s.area,s.endurance,1);s.peak=wave;if(s.used>=1){s.turns=s.clamp=s.good=0;gone=true;return;}}
   if(across<.25*s.sway){const double go=.5*s.sway*(1-s.phi)/(.7*s.ease*back_rate(s)),back=turned_back(s,creeping_slip(s,go,go,s.clamp),s.clamp);s.sway=across;if(back>0 && band[i]<=1){turn(s,-std::min(back,s.turns));gone|=!clamps(s);}}},[](int,V){},[](const Pinch&,V,V){});
  if(gone){planned=false;return false;}
  if(most+g/std::max(1e-9,limit[p])<1)return true;
  // Near the edge: the same question as in lets_go(), with this load as one more signal.
  const int channel=6+int(signals.size());signals.push_back({1,0,0});asked[p].push_back({channel,f,m});share_anew(p);const bool off=lets_go(p,b);asked[p].pop_back();share_anew(p);signals.pop_back();return !off;
 }
 // Hands every burden on, from the outermost piece inwards, until a base or a loose piece has it.
 void bear(){
  if(laden.empty())return;
  if(!planned || limit.size()!=pieces.size()){for(int p:laden)burden[p].on=false;laden.clear();return;}
  while(!laden.empty()){
   auto top=std::max_element(laden.begin(),laden.end(),[&](int x,int y){return rank[x]<rank[y];});const int p=*top;laden.erase(top);auto& q=burden[p];q.on=false;if(!passes(p))continue;
   const V f=q.f,m=q.m;const auto& r=pieces[pieces[p].root];const bool rides=r.node>=0;const M back=rides?transpose(r.R):M{};auto here=[&](V at){return rides?r.place(at):at;};auto out=[&](V v){return rides?r.R*v:v;};
   const V force=back*f,moment=back*(m-cross(here(pieces[p].centre),f));const Base feel=rides?felt(p):bases[pieces[p].base];const double g=norm(feel.a)+norm(feel.hum)+norm(feel.alpha);
   if(!stands_up(p,force,moment,feel,g)){release(p);continue;}
   const bool held=split(p,force,moment,[&](int i,double axial,double,double,V side,V lean){const auto& s=screws[i];const V on=out(side+s.axis*axial);press(s.host,on,cross(here(s.at),on)+out(lean));},[&](int i,V on){
    const auto& t=ties[i];const V go=out(on);press_at(t.a,here(t.at),go);
    if(t.b!=p && passes(t.b) && !stands_up(t.b,-on,cross(t.at-pieces[t.b].centre,-on),feel,g))release(t.b);},[&](const Pinch& c,V on,V lean){const V go=out(on)*.5,turn=out(lean)*.5,at=here(screws[c.screw].at);for(int to:{c.a,c.b})press(to,go,cross(at,go)+turn);});
   if(!held && pieces[p].lies>=0)press(pieces[p].lies,f,m);
  }
 }
 // What a piece feels that rides on a loose one, in its own axes. Worked out from the last step.
 std::vector<Base> ridden;
 Base felt(int p)const{const int n=pieces[pieces[p].root].node;return n>=0 && n<int(ridden.size())?ridden[n]:bases[pieces[p].base];}
 void row(int b,int a,V n,V rb,V ra,double f,double k){lines.push_back({b,a,b>=0?n:V{},b>=0?cross(rb,n):V{},a>=0?n:V{},a>=0?cross(ra,n):V{},f,k});}
 struct Cross {int piece,host,at;V p,q,on[3],back[3];};std::vector<Cross> crossings;      // a touch between two bases: its three rows, and where and how each side feels them in its own axes
 double along(const Line& l,const double* u)const{double s=0;auto at=[&](int n,V x,V t){const double* v=u+6*n;return x.x*v[0]+x.y*v[1]+x.z*v[2]+t.x*v[3]+t.y*v[4]+t.z*v[5];};
  if(l.b>=0)s+=at(l.b,l.lb,l.tb);
  if(l.a>=0)s-=at(l.a,l.la,l.ta);
  if(l.c>=0)s+=at(l.c,l.lc,l.tc);
  if(l.d>=0)s-=at(l.d,l.ld,l.td);
  return s;}
 // What touches between two pieces that may touch in this step. It writes to nothing but this neighbourhood, so that several can be worked out at a time.
 void feel(Beside& two,double went,double stride,double h){
  auto arm=[&](int p,V at){const auto& r=pieces[pieces[p].root];return r.node<0?V{}:r.R*(at-r.c);};
  const double soon=went+stride;auto& patches=two.patches;auto& hits=two.hits;auto& dues=two.dues;auto& felt_=two.felt;felt_.clear();
   if(two.looked<0 || went-two.looked>.2)compare(two,went);
   double pair_due=two.looked+.2;
   for(auto& pair:two.pairs){if(soon<pair.due){pair_due=std::min(pair_due,pair.due);continue;}
   const auto& s=shapes[pair.host];const int piece=shapes[pair.shape].piece;const bool in=s.kind==Bulk::hollow;const int a=node(s.piece);
   if(!pair.opened){if(!in){const double gap=clearance(pair.shape,pair.host);if(gap>std::max(stride,.02)){pair.due=went+gap;pair_due=std::min(pair_due,pair.due);continue;}}open(two,pair);two.ringed|=pair.ringed;}
   const Passage to=passage_to(piece,s.piece);const auto& r=pieces[pieces[s.piece].root];const M back=transpose(s.turn);double first=1e30;
   for(int f=pair.first;f<pair.first+pair.count;f++){auto& patch=patches[f];if(soon<patch.due){first=std::min(first,patch.due);continue;}
    if(patch.first<0){if(const double gap=clearance(pair.host,tuft(pair,patch),to);gap>stride){patch.due=went+gap;first=std::min(first,patch.due);continue;}unfold(two,pair,patch,to,went);}
    double patch_due=1e30;
   for(int i=patch.first;i<patch.first+patch.count;i++){double& due=dues[i];if(soon<due){patch_due=std::min(patch_due,due);continue;}auto& q=hits[i];
    const V at=to(q.point);V out;double d;
    if(in){d=-depth(s,back*(at-s.at),out);out=-(s.turn*out);}
    else if(s.kind==Bulk::drawn){if(!q.begun && !begin(pair,q,at)){due=1e30;continue;}d=depth(*metal(pair.host),q,at,went);out=q.side;if(!q.via){due=went-d;patch_due=std::min(patch_due,due);continue;}}
    else {d=depth(s,back*(at-s.at),out,q.via);out=s.turn*out;}
    d-=q.allow;due=went-d;if(d<=-stride){patch_due=std::min(patch_due,due);continue;}      // it cannot get there within this step
    if(r.node>=0)out=r.R*out;
    const V here_=place(piece,q.point),p=over(piece,s.piece,here_),v=over_turn(piece,s.piece,speed(piece,q.point))+drift(piece,s.piece,p)-speed(s.piece,s.at)-(a<0?V{}:cross(r.w,p-place(s.piece,s.at)));
    if(q.spare){q.spare=false;two.spared--;const double more=two.dent-q.told;q.allow+=more;d-=more;}
    if(d-h*dot(v,out)>0 && d<=.1 && !q.sure){q.sure=true;if(!in && hooks(pair.shape,pair.host,q.point)){due=1e30;continue;}}
    if(d-h*dot(v,out)<=0 || d>.1){due=went-d;patch_due=std::min(patch_due,due);continue;}
    patch_due=std::min(patch_due,due);
    felt_.push_back({i,piece,s.piece,d,p,here_,v,out,arm(piece,q.point),a<0?V{}:p-r.c-r.x,s.piece==two.m?p:over(two.p,two.m,p),s.piece==two.m?out:-over_turn(two.p,two.m,out)});}
    patch.due=patch_due;first=std::min(first,patch_due);}
   pair.due=first;pair_due=std::min(pair_due,first);}
   // A face that rests on another is held where it touches at three or four points far apart; what lies between them says the same again. Four stay, more only where
   // the way out is another one; each stands for its share of the rest, and these are asked again when the two have gone .3 mm against each other.
   int stay=int(felt_.size());
   if(stay>4){auto apart_=[](const Touching& x,const Touching& y){const V e=x.spot-y.spot,f=x.off-y.off;return dot(e,e)+.01*dot(f,f);};
    V mid{};for(const auto& x:felt_)mid+=x.spot*(1./felt_.size());std::size_t out_=0;for(std::size_t k=1;k<felt_.size();k++)if(norm(felt_[k].spot-mid)>norm(felt_[out_].spot-mid)+1e-6)out_=k;
    std::swap(felt_[0],felt_[out_]);      // the outermost first
    static thread_local std::vector<double> away;away.assign(felt_.size(),1e30);stay=1;
    for(;stay<8;stay++){std::size_t far=stay;double most=-1;for(std::size_t k=stay;k<felt_.size();k++){away[k]=std::min(away[k],apart_(felt_[k],felt_[stay-1]));if(away[k]>most)most=away[k],far=k;}
     if(far>=felt_.size() || (stay>=4 && !(most>.0025 && std::none_of(felt_.begin(),felt_.begin()+stay,[&](const Touching& x){return dot(x.off,felt_[far].off)>.8;}))))break;
     std::swap(felt_[stay],felt_[far]);std::swap(away[stay],away[far]);}
    // One between them that is clearly deeper stays too.
    std::size_t deep=0;double most=0;for(std::size_t k=0;k<felt_.size();k++){if(int(k)<stay)most=std::max(most,felt_[k].d);if(felt_[k].d>felt_[deep].d)deep=k;}
    if(int(deep)>=stay && felt_[deep].d>most+1e-4)std::swap(felt_[stay++],felt_[deep]);
    for(std::size_t k=stay;k<felt_.size();k++){auto& q=hits[felt_[k].i];q.spare=true;q.told=two.dent;two.spared++;dues[felt_[k].i]=went+3e-4;}}
   felt_.resize(stay);two.due=pair_due;
 }
 unsigned turn_=0;double last_h=0;                     // number of the step, and how long the last one was
 static M turned_by(V by){const double angle=norm(by);return angle>1e-12?basis(rotation(by,angle)):M{};}
 // `v` is the way of the last step over its time, seen from the base. From it the pace for a standing onlooker, against the middle of the base and in its axes: how far the base turned
 // in that step is taken out exactly. `with`: its turn in that step, `now`: what it had at the end.
 static V flies(V r,V v,V with,V now,double h){return (r-transpose(turned_by(with*h))*(r-(v+cross(now-with,r))*h))/h;}
 V flies(int p,V now)const{const auto& a=pieces[pieces[p].root];const auto& b=bases[a.base];const V r=a.c+a.x-b.at;return last_h>0?flies(r,a.v,b.was,now,last_h):a.v+cross(now,r);}
 // How a body spins on when nothing touches it, for one step: its angular momentum stays, and it turns about its own three axes one after the other and back, each time by the
 // exact angle (Dullweber, Leimkuhler, McLachlan, J. Chem. Phys. 107, 1997). So a thin rod that spins about its length does not gain by it. `back`: from the axes of the base
 // before the step to those after it, `then` and `base`: its pace at these two. Gives the pace against the base after the step and how it then lies.
 struct Spun {V w;Q q;};
 static Spun spins_on(const Member& p,V then,V base,Q back,double h){
  V l=transpose(p.R)*(p.I*(then+p.w));const double a[3]={1/p.i.x,1/p.i.y,1/p.i.z};Q q=p.q;const int parts=std::clamp(int(norm(p.w+then)*h/.2)+1,1,8);const double g=h/parts;
  auto turn=[&](int k,double part){const double angle=(&l.x)[k]*a[k]*part;const V axis{k==0?1.:0.,k==1?1.:0.,k==2?1.:0.};const Q by=rotation(axis,angle);l=transpose(basis(by))*l;q=q*by;};
  for(int i=0;i<parts;i++){turn(0,g/2);turn(1,g/2);turn(2,g);turn(1,g/2);turn(0,g/2);}
  q=normalized(back*q);return {basis(q)*V{l.x*a[0],l.y*a[1],l.z*a[2]}-base,q};}
 // One step of all loose pieces together: implicit in every elastic member, so that a stiff screw cannot blow up.
 void move(double h){
  // What hangs loose on a base and how the base moves decide each other. If the base heard of it a step late, a heavy piece that swings with it would
  // feed itself. So a base with a mass is part of the same equations: `a0` and `alpha0` are its motion without what loose pieces did to it.
  V a0[6],alpha0[6];
  for(int k=0;k<6;k++){auto& b=bases[k];a0[k]=b.a;alpha0[k]=b.alpha;if(b.mass>0){a0[k]=a0[k]-b.own;alpha0[k]=alpha0[k]-b.own_turn;}b.force=b.moment={};}
  clock+=h;
  // What is struck and still sits tight is asked before the step whether it stands the blow. If not, it takes part in this very step as a body of its own:
  // else its first instant would go into the base as into a wall.
  struct Blow {int p;V at,f;};static thread_local std::vector<Blow> blows;struct Dent {int k,i;double much;};static thread_local std::vector<Dent> dents;turn_=std::max(1u,turn_+1);
  again:
  if(!planned)plan();
  if(nodes.empty() && !between.open)return;
  blows.clear();dents.clear();
  if(!met)meet();else keep_up();
  scan();
  const int n=int(nodes.size());lines.clear();dozing.assign(n,0);for(int k=0;k<n;k++)dozing[k]=walks[k].dozes;
  auto idle=[&](int x,int y){return (x<0 || dozing[x]) && (y<0 || dozing[y]);};      // nothing between these two can change
  int blocks=n,block_of[6]={-1,-1,-1,-1,-1,-1};for(int p:nodes){const int b=pieces[p].base;if(bases[b].mass>0 && block_of[b]<0)block_of[b]=blocks++;}
  if(between.open)for(int b:{between.one,between.two})if(bases[b].mass>0 && block_of[b]<0)block_of[b]=blocks++;
  crossings.clear();
  struct Seat {int i;V rb,ra,axis,t,e1,e2,turn;double z;int at;bool bears=false;};static thread_local std::vector<Seat> seats;seats.clear();
  auto arm=[&](int p,V at){const auto& r=pieces[pieces[p].root];return r.node<0?V{}:r.R*(at-r.c);};
  touches.clear();auto shut=[&]{if(!touches.empty() && touches.back().to<0)touches.back().to=int(lines.size());};
  auto touch=[&](int b,int a){shut();if(passes(b) || (a>=0 && passes(a)))touches.push_back({b,a,int(lines.size()),-1});};
  for(int i:busy){auto& s=screws[i];if(!s.holds() || idle(node(s.part),node(s.host)))continue;
   touch(s.part,s.host);const int b=node(s.part),a=node(s.host);const auto& ra=pieces[pieces[s.host].root];Seat q;q.i=i;q.rb=arm(s.part,s.at);q.ra=arm(s.host,s.at);
   const M frame=a<0?M{}:ra.R;q.axis=frame*s.axis;const V d=apart(s);q.z=dot(d,q.axis);q.t=d-q.axis*q.z;
   const M rel=transpose(frame)*(b<0?M{}:pieces[pieces[s.part].root].R);q.turn=frame*V{.5*(rel.y.z-rel.z.y),.5*(rel.z.x-rel.x.z),.5*(rel.x.y-rel.y.x)};
   q.e1=unit(std::abs(q.axis.y)<.9?cross(q.axis,V{0,1,0}):cross(q.axis,V{1,0,0}));q.e2=cross(q.axis,q.e1);q.at=int(lines.size());
   const V pace=speed(s.part,s.at)-speed(s.host,s.at);const double kf=back_rate(s),kb=s.rate/(1-s.phi),wide=band[i];
   if(wide>1){          // a band round a spigot: friction all round it, no faces that could part
    const V e=q.t+q.axis*q.z-s.slid,ahead=e+pace*h;const double grip=s.stick*wide*s.clamp,k=.7*kf;const double size=norm(ahead);
    if(k*size>grip){const double c=grip/std::max(1e-3,size/h);row(b,a,q.axis,q.rb,q.ra,0,c);row(b,a,q.e1,q.rb,q.ra,0,c);row(b,a,q.e2,q.rb,q.ra,0,c);}
    else for(V x:{q.axis,q.e1,q.e2})row(b,a,x,q.rb,q.ra,-k*dot(e,x),h*k);
    const double kr=.5*kf*s.face()*s.face(),cap=grip*s.face();const V spin=turnpace(s.part)-turnpace(s.host);const double next=norm(q.turn+spin*h);const bool slips=kr*next>cap;const double damp=slips?cap/std::max(.02,next/h):h*kr;
    for(V x:{q.axis,q.e1,q.e2})lines.push_back({b,a,{},b>=0?x:V{},{},a>=0?x:V{},slips?0:-kr*dot(q.turn,x),damp});
    seats.push_back(q);continue;}
   const double gap=s.clamp>0?0.:std::max(0.,s.seated()-s.turns)*s.pitch,zn=q.z+h*dot(pace,q.axis);
   const double face=s.clamp-kf*q.z,shank=s.clamp>0?s.clamp+kb*q.z:kb*(q.z-gap);const bool pressed=std::max(face,s.clamp-kf*zn)>0,pulled=std::max(shank,s.clamp>0?s.clamp+kb*zn:kb*(zn-gap))>0;      // now or at the end of the step, see the rings below
   if(pressed)row(b,a,q.axis,q.rb,q.ra,face,h*kf);
   if(pulled)row(b,a,q.axis,q.rb,q.ra,-shank,h*kb);
   const double N=pressed?std::max(0.,.5*(face+s.clamp-kf*zn)):0.;
   if(N>0){const double k=.7*kf,most=s.stick*N;const V e=q.t-s.slid,v=pace-q.axis*dot(pace,q.axis),ahead=e+v*h;const double size=norm(ahead);
    if(k*size>most){const double c=most/std::max(1e-3,size/h);row(b,a,q.e1,q.rb,q.ra,0,c);row(b,a,q.e2,q.rb,q.ra,0,c);}
    else {row(b,a,q.e1,q.rb,q.ra,-k*dot(e,q.e1),h*k);row(b,a,q.e2,q.rb,q.ra,-k*dot(e,q.e2),h*k);}
    // The pressed ring resists leaning and turning as far as the faces stay on each other.
    const double R=s.face(),kr=.5*kf*R*R;const V lean=q.turn,spin=turnpace(s.part)-turnpace(s.host);
    for(int x=0;x<3;x++){const V d=x==0?q.axis:x==1?q.e1:q.e2;const double have=dot(lean,d),next=have+h*dot(spin,d),cap=(x==0?s.stick:.7)*N*R;Line l{b,a,{},b>=0?d:V{},{},a>=0?d:V{},-kr*have,h*kr};
     if(kr*std::abs(next)>cap){l.f=0;l.k=cap/std::max(.02,std::abs(next)/h);}lines.push_back(l);}}
   // Leant further than the pressed faces give, the part stands on their edge and levers the shank out: the longer the lean, the harder the pull.
   if(const V flat=q.turn-q.axis*dot(q.turn,q.axis);norm(flat)>1e-7){const V o=unit(flat),e=cross(q.axis,o)*(-s.edge());const double deep=norm(flat)*s.edge()-q.z-2*s.clamp/kf,next=deep-h*(dot(pace,q.axis)+dot(turnpace(s.part)-turnpace(s.host),cross(e,q.axis)));
    if(std::max(deep,next)>0)row(b,a,q.axis,q.rb+e,q.ra+e,kf*deep,h*kf);}
   // The shank in its hole.
   const V in=q.t+s.off;const double r=norm(in);if(r>s.hole){row(b,a,in/r,q.rb,q.ra,-kb*(r-s.hole),h*kb);q.bears=true;}
   if(pulled){const V bow=q.t-s.bent;const double k=s.bending();const V f=-bow*k;row(b,a,q.e1,q.rb,q.ra,dot(f,q.e1),h*k);row(b,a,q.e2,q.rb,q.ra,dot(f,q.e2),h*k);}
   seats.push_back(q);}
  auto light=[&](int n,V r,V dir){const auto& p=pieces[nodes[n]];const V t=transpose(p.R)*cross(r,dir);return 1/p.m+t.x*t.x/p.i.x+t.y*t.y/p.i.y+t.z*t.z/p.i.z;};      // how easily a point of a piece gives way
  struct Knot {int i,at;V n;double x;int lean=-1;};static thread_local std::vector<Knot> knots;knots.clear();
  for(int i:tied){auto& t=ties[i];if(!fast(t) || idle(node(t.b),node(t.a)))continue;touch(t.b,t.a);const int b=node(t.b),a=node(t.a);const auto& r=pieces[pieces[t.a].root];const M frame=a<0?M{}:r.R;const V axis=frame*t.axis;
   const V v=speed(t.b,t.at);
   if(t.kind==Tie::rope){const V d=apart(t);const double len=norm(d);if(len<1e-9)continue;const V o=d/len;const double x=len-t.reach-t.set,xn=x+h*dot(v-speed(t.a,t.to),o);
    if(xn>0){knots.push_back({i,int(lines.size()),o,x});row(b,a,o,arm(t.b,t.at),arm(t.a,t.to),-t.rate*std::max(0.,x),h*t.rate);}
    if(t.rod>0){const double k=t.rod/std::max(.002,norm(turnpace(t.b)-turnpace(t.a)));for(V e:{V{1,0,0},V{0,1,0},V{0,0,1}})lines.push_back({b,a,{},b>=0?e:V{},{},a>=0?e:V{},0,k});
     const V go=v-speed(t.a,t.to),aside=go-o*dot(go,o);const double c=t.rod/len/std::max(.002*len,norm(aside));for(V e:{side_of(o),cross(o,side_of(o))})row(b,a,e,arm(t.b,t.at),arm(t.a,t.to),0,c);}      // the piece on its rivet, and the strip on its other end
    continue;}
   const V d=apart(t),dv=v-speed(t.a,t.at);const double z=dot(d,axis),zn=z+h*dot(dv,axis);
   if(t.kind==Tie::pad){
    const double x=t.reach-z,xn=t.reach-zn,solid=t.reach+t.room;if(xn>0 && norm(d-axis*z)<.2){const double k=xn>solid?50*t.rate:t.rate,f=t.rate*std::max(0.,x)+(k-t.rate)*std::max(0.,x-solid);const double opens=dot(dv,axis);double loss=k*t.lag;if(opens*loss>f)loss=std::max(0.,f)/opens;
     knots.push_back({i,int(lines.size()),axis,x});row(b,a,axis,arm(t.b,t.at),arm(t.a,t.at),f,h*k+loss);}continue;}
   if(t.open && std::abs(z)>t.reach){t.gone=true;planned=false;continue;}
   if(t.rod>0){const V spin=turnpace(t.b)-turnpace(t.a);
    lines.push_back({b,a,{},b>=0?axis:V{},{},a>=0?axis:V{},0,.12*t.load*t.rod/std::max(.002,std::abs(dot(spin,axis)))});      // greased steel (usual value)
    const V mine=(b<0?M{}:pieces[pieces[t.b].root].R)*t.axis,lean=cross(axis,mine);const double much=norm(lean),free=2*t.room/t.bush,k=t.rate*t.bush*t.bush/4;
    if(much>1e-9)if(const V u=lean/much;std::max(much,much+h*dot(spin,u))>free){lines.push_back({b,a,{},b>=0?u:V{},{},a>=0?u:V{},-k*std::max(0.,much-free),h*k});knots.push_back({i,-1,u,much,int(lines.size())-1});}}
   const V side=d-axis*z;const double r0=norm(side);const V ahead=side+(dv-axis*dot(dv,axis))*h;const double r1=norm(ahead);
   // What touches now stays in the equations for this step, also when its last push has set it moving off: else it would hop on and off with every step.
   if(r1>t.room || r0>t.room){const V o=r1>t.room?ahead/r1:side/r0;knots.push_back({i,int(lines.size()),o,r0});row(b,a,o,arm(t.b,t.at),arm(t.a,t.at),-t.rate*std::max(0.,std::min(r0,dot(side,o))-t.room),h*t.rate);
    const V o2=cross(axis,o);row(b,a,o2,arm(t.b,t.at),arm(t.a,t.at),-t.rate*(1-t.room/std::max(r0,r1))*dot(side,o2),h*t.rate*(1-t.room/std::max(r0,r1)));}
   if(!t.open && std::max(std::abs(zn),std::abs(z))>t.reach){const double sign=(std::abs(zn)>t.reach?zn:z)<0?-1:1;knots.push_back({i,int(lines.size()),axis*sign,z});row(b,a,axis*sign,arm(t.b,t.at),arm(t.a,t.at),-t.rate*std::max(0.,std::abs(z)-t.reach),h*t.rate);}
  }
  static thread_local std::vector<int> faces;faces.clear();      // rows that may push and never pull
  // First who has to be asked at all, then all of these at the same time, then what they push, one after the other.
  struct Ask {int k,bunch,team;double went,stride;};static thread_local std::vector<Ask> asks_;auto& asks=asks_;asks.clear();
  for(int team_=0;team_<int(couples.size());team_++){auto& team=couples[team_];if(team.count==0 || (!team.apart && idle(team.a,team.b)))continue;
   const double gone=team.went,stride=team.stride*h;if(gone+stride<team.due)continue;double team_due=1e30;
   for(int b=team.first;b>=0;b=bunches[b].next){auto& bunch=bunches[b];if(gone+stride<bunch.due){team_due=std::min(team_due,bunch.due);continue;}double bunch_due=1e30;
    for(int k=bunch.first;k>=0;k=ends[k].next){if(gone+stride<ends[k].due)bunch_due=std::min(bunch_due,ends[k].due);else asks.push_back({k,b,team_,gone+besides[k].zero,stride});}
    bunch.due=bunch_due;}
   team.due=team_due;}
  // The ones with most points come first and go alone, the others in lots of equal weight.
  static thread_local std::vector<std::array<int,2>> heavy_,lots_;auto& lots=lots_;lots.clear();heavy_.clear();long all_=0;auto weighs=[&](int i){return 20+int(besides[asks[i].k].hits.size());};
  for(int i=0;i<int(asks.size());i++)all_+=weighs(i);
  const long lot=std::max(400l,all_/32);long load_=0;
  for(int i=0,from=0;i<int(asks.size());i++){const int w=weighs(i);if(w>=lot){if(i>from)lots.push_back({from,i});heavy_.push_back({-w,i});from=i+1;load_=0;continue;}
   load_+=w;if(load_>=lot || i+1==int(asks.size())){lots.push_back({from,i+1});from=i+1;load_=0;}}
  std::sort(heavy_.begin(),heavy_.end());lots.insert(lots.begin(),heavy_.size(),{});for(std::size_t i=0;i<heavy_.size();i++)lots[i]={heavy_[i][1],heavy_[i][1]+1};
  crew().run(int(lots.size()),1,[&](int l){for(int i=lots[l][0];i<lots[l][1];i++){const auto& ask=asks[i];auto& two=besides[ask.k];if(two.felt_at!=turn_){feel(two,ask.went,ask.stride,h);two.felt_at=turn_;}}});
  for(const auto& ask:asks){auto& two=besides[ask.k];if(two.away)leaving.push_back(ask.k);
   auto& bunch=bunches[ask.bunch];bunch.due=std::min(bunch.due,ends[ask.k].due=two.due-two.zero);couples[ask.team].due=std::min(couples[ask.team].due,bunch.due);
   const auto& felt_=two.felt;const int stay=int(felt_.size());if(!stay)continue;
   const double many=stay?1+double(two.spared)/stay:1;double dent=0;
   for(int k=0;k<stay;k++){const auto& x=felt_[k];auto& q=two.hits[x.i];const int piece=x.piece,host=x.host,mine=node(piece),a=node(host);const V p=x.p,out=x.out,v=x.v,rb=x.rb,ra=x.ra;
    const V mine_out=over_turn(host,piece,out);const Press on=press(x.d,dot(v,out),h,mine>=0?light(mine,rb,mine_out):a>=0?light(a,ra,out):bases[pieces[piece].base].mass>0?1/bases[pieces[piece].base].mass:0,many);q.allow+=on.dent;dent=std::max(dent,on.dent);if(on.dent>0)dents.push_back({ask.k,x.i,on.dent});
    for(int y:{mine,a})if(y>=0 && dozing[y] && (on.mean>1 && dot(v,v)>1e-4)){walks[y].dozes=false;walks[y].still=0;}      // from the next step on
    blows.push_back({piece,x.here,mine_out*on.mean});blows.push_back({host,p,out*-on.mean});
    const V side=v-out*dot(v,out);const double N=on.mean,c=.4*N/std::max(creep,norm(side));const V e1=unit(std::abs(out.y)<.9?cross(out,V{0,1,0}):cross(out,V{1,0,0}));
    if(across(piece,host)){                            // each side goes along with its own base, and the two bases pass each other
     shut();Cross t{piece,host,int(lines.size()),x.here,p,{},{}};const int one=block_of[pieces[piece].base],two_=block_of[pieces[host].base];const V past=drift(piece,host,p),from=x.here-bases[pieces[piece].base].at,to_=p-bases[pieces[host].base].at;
     faces.push_back(int(lines.size()));const V way[3]={out,e1,cross(out,e1)};for(int j=0;j<3;j++){const V e=way[j],o=over_turn(host,piece,e);const double g=j?c:on.k;t.on[j]=o;t.back[j]=e;
      Line l{mine,a,mine>=0?o:V{},mine>=0?cross(rb,o):V{},a>=0?e:V{},a>=0?cross(ra,e):V{},(j?0:on.f)-g*dot(past,e),g};if(one>=0){l.c=one;l.lc=o;l.tc=cross(from,o);}if(two_>=0){l.d=two_;l.ld=e;l.td=cross(to_,e);}lines.push_back(l);}
     crossings.push_back(t);continue;}
    touch(piece,host);faces.push_back(int(lines.size()));row(mine,a,out,rb,ra,on.f,on.k);row(mine,a,e1,rb,ra,0,c);row(mine,a,cross(out,e1),rb,ra,0,c);}
   if(dent>0){two.dent+=dent;dents.push_back({ask.k,-1,dent});}}
  static thread_local std::vector<Floor> floors_;auto& floors=floors_;floors.resize(low.size());
  M back_by[6];Q back_q[6];for(int b=0;b<6;b++){const double angle=norm(bases[b].w)*h;back_q[b]=angle>1e-12?conj(rotation(bases[b].w,angle)):Q{};back_by[b]=transpose(turned_by(bases[b].w*h));}
  crew().run(int(low.size()),16,[&](int i){auto& q=low[i];if(dozing[q.node])return;const V p=place(q.piece,q.point);floors[i]=ground_near?ground_near(pieces[q.piece].base,p,q.asked,q.floor,q.up):ground(pieces[q.piece].base,p);
   // The way that this point of the ground goes in the step, seen from a base that turns meanwhile.
   const auto& b=bases[pieces[q.piece].base];const V r=p-b.at,on=floors[i].pace+cross(b.w,r);floors[i].pace=(back_by[pieces[q.piece].base]*(r+on*h)-r)/h;});
  for(auto& q:low){q.at=-1;if(dozing[q.node])continue;
   const V p=place(q.piece,q.point);const auto& g=floors[&q-low.data()];const V v=speed(q.piece,q.point)-g.pace;const double in=dot(g.at-p,g.up);q.deep=std::min(q.deep,std::max(0.,in));const double d=in-q.deep,dn=d-h*dot(v,g.up);
   if(dn<=0 || d>.1)continue;
   const Press push=press(d,dot(v,g.up),h,light(q.node,arm(q.piece,q.point),g.up));q.deep+=push.dent;const V rb=arm(q.piece,q.point),side=v-g.up*dot(v,g.up);const double N=push.mean,c=.5*N/std::max(creep,norm(side));      // half its weight in friction on stone (estimate)
   const V e1=unit(cross(g.up,std::abs(g.up.x)<.9?V{1,0,0}:V{0,0,1})),e2=cross(g.up,e1);touch(q.piece,-1);q.at=int(lines.size());faces.push_back(q.at);
   // The ground does not go along with the base, the point does.
   const int home=block_of[pieces[q.piece].base];const V from=p-bases[pieces[q.piece].base].at;
   auto on=[&](V e,double f,double k){row(q.node,-1,e,rb,{},f,k);if(home>=0){auto& l=lines.back();l.a=home;l.la=-e;l.ta=-cross(from,e);}};
   on(g.up,push.f+push.k*dot(g.pace,g.up),push.k);
   for(V e:{e1,e2})on(e,c*dot(g.pace,e),c);}
  bool freed=false;
  for(std::size_t k=0;k<blows.size();k++){const int p=blows[k].p;if(p<0 || pieces[p].loose || pieces[p].fixed || !passes(p))continue;
   const auto& r=pieces[pieces[p].root];const bool rides=r.node>=0;V f{},m{};for(std::size_t j=k;j<blows.size();j++)if(blows[j].p==p){f+=blows[j].f;m+=cross(blows[j].at-(rides?r.place(pieces[p].centre):pieces[p].centre),blows[j].f);blows[j].p=j==k?p:-1;}
   if(rides){const M back=transpose(r.R);f=back*f;m=back*m;}
   const Base feel=rides?felt(p):bases[pieces[p].base];if(!stands_up(p,f,m,feel,norm(feel.a)+norm(feel.hum)+norm(feel.alpha),true)){release(p);freed=true;}}
  if(freed){for(const auto& x:dents)(x.i<0?besides[x.k].dent:besides[x.k].hits[x.i].allow)-=x.much;goto again;}
  auto quick=[&](int k){const auto& p=pieces[nodes[k]];return norm(p.v)+norm(p.w)*walks[k].size>.1;};pulled.assign(n,0);
  shut();for(auto& l:lines){const bool b=l.b>=0 && l.b<n,a=l.a>=0 && l.a<n;if(a && b){if(quick(l.a))pulled[l.b]=1;if(quick(l.b))pulled[l.a]=1;}
   if(b && dozing[l.b])l.b=-1;
   if(a && dozing[l.a])l.a=-1;}
  // Assemble (M + h K) v = M v0 + h f, only the blocks of those that touch.
  const int N=6*blocks;static thread_local Blocks sum;sum.clear(blocks);rhs.assign(N,0.);auto cell=[&](int i,int j)->double&{return sum.cell(i,j);};
  static thread_local std::vector<double> old;old.resize(N);struct Extra {V f,m;};static thread_local std::vector<Extra> extra;extra.resize(n);static thread_local std::vector<V> free_v,free_w;free_v.resize(n);free_w.resize(n);
  static thread_local std::vector<Spun> spun;spun.assign(n,{});
  for(int k=0;k<n;k++){auto& p=pieces[nodes[k]];const auto& b=bases[p.base];p.I=p.R*M{{p.i.x,0,0},{0,p.i.y,0},{0,0,p.i.z}}*transpose(p.R);
   if(dozing[k]){extra[k]={};free_v[k]=free_w[k]={};for(int j=0;j<6;j++){cell(6*k+j,6*k+j)=1;old[6*k+j]=0;}continue;}
   const double hum=std::sin(b.phase);const V feel=a0[p.base]+b.hum*hum,r=p.c+p.x-b.at,rb=p.c-b.at;
   // Off a base that turns it flies straight and spins on, however far the base turns in a step: first the pace that a standing onlooker sees, and from that where the base
   // finds it after this one. Taken as forces at the start of the step, what it leaves by would grow with every turn.
   const V then=b.w-alpha0[p.base]*h,seen=last_h>0?flies(r,p.v,b.was,then,last_h):p.v+cross(then,r),cor=(p.v-(back_by[p.base]*(r+seen*h)-r)/h)/h;
   auto there=[&](V at){return feel+cross(alpha0[p.base],at)+cross(b.w,cross(b.w,at));};
   const V Iw=p.I*p.w,round=p.I*((p.w-(spun[k]=spins_on(p,then,b.w,back_q[p.base],h)).w)/h),swung=cross(b.w,V{p.i.x*b.w.x,p.i.y*b.w.y,p.i.z*b.w.z});
   const V f=(feel+cor)*-p.m+p.R*p.push,t=p.R*p.twist-round;
   // The base bears the piece as if it sat still where it was built; this is what it feels besides.
   auto& e=extra[k];e.f=p.R*p.push-(cor+feel-there(rb))*p.m;e.m=cross(r,p.R*p.push-(cor+feel)*p.m)+cross(rb,there(rb))*p.m+p.R*p.twist-round+swung+V{p.i.x*alpha0[p.base].x,p.i.y*alpha0[p.base].y,p.i.z*alpha0[p.base].z};
   const double m0[6]={p.m*p.v.x+h*f.x,p.m*p.v.y+h*f.y,p.m*p.v.z+h*f.z,Iw.x+h*t.x,Iw.y+h*t.y,Iw.z+h*t.z};
   for(int j=0;j<6;j++)rhs[6*k+j]=m0[j];
   free_v[k]=p.v+f*(h/p.m);const V tl=transpose(p.R)*t;free_w[k]=p.w+p.R*V{tl.x/p.i.x,tl.y/p.i.y,tl.z/p.i.z}*h;
   for(int j=0;j<3;j++)cell(6*k+j,6*k+j)=p.m;
   cell(6*k+3,6*k+3)=p.I.x.x;cell(6*k+4,6*k+3)=p.I.x.y;cell(6*k+4,6*k+4)=p.I.y.y;cell(6*k+5,6*k+3)=p.I.x.z;cell(6*k+5,6*k+4)=p.I.y.z;cell(6*k+5,6*k+5)=p.I.z.z;
   const double u[6]={p.v.x,p.v.y,p.v.z,p.w.x,p.w.y,p.w.z};for(int j=0;j<6;j++)old[6*k+j]=u[j];
   // The base: M Y + sum J'D (v - v0) = h sum J' push, with J the way a piece goes along with it. The piece itself: D (v - v0) + D J Y = h f.
   const int q=6*block_of[p.base];if(q<0)continue;
   const V x=p.x,c0=rb,i0=p.i,l=p.v*p.m+e.f*h,g=cross(r,p.v*p.m)+Iw+e.m*h;const double lg[6]={l.x,l.y,l.z,g.x,g.y,g.z};for(int j=0;j<6;j++)rhs[q+j]+=lg[j];
   const double rx[3][3]={{0,-r.z,r.y},{r.z,0,-r.x},{-r.y,r.x,0}},xx[3][3]={{0,-x.z,x.y},{x.z,0,-x.x},{-x.y,x.x,0}},I[3][3]={{p.I.x.x,p.I.x.y,p.I.x.z},{p.I.x.y,p.I.y.y,p.I.y.z},{p.I.x.z,p.I.y.z,p.I.z.z}};
   const double rv[3]={r.x,r.y,r.z},cv[3]={c0.x,c0.y,c0.z},iv[3]={i0.x,i0.y,i0.z},rr=dot(r,r),cc=dot(c0,c0);
   for(int i=0;i<3;i++){cell(q+i,6*k+i)+=p.m;for(int j=0;j<3;j++){cell(q+3+i,6*k+j)+=p.m*rx[i][j];cell(q+3+i,6*k+3+j)+=I[i][j];cell(q+3+i,q+j)+=p.m*xx[i][j];}      // its mass counts where it is now, not where it was built
    for(int j=0;j<=i;j++)cell(q+3+i,q+3+j)+=I[i][j]-(i==j?iv[i]:0)+p.m*((i==j?rr-cc:0)-rv[i]*rv[j]+cv[i]*cv[j]);}}
  // A base weighed with another table than its pieces may hold less than has come loose on it, and a body with less mass than none would answer a
  // push by coming towards it. Where less than a tenth would be left the tables disagree, and as much stays in it as leaves it half of itself: `spare` is what is then counted twice.
  double spare[6][6][6];bool heavy[6]{};
  for(int b=0;b<6;b++)if(block_of[b]>=0){auto& X=spare[b];for(auto& row:X)for(double& x:row)x=0;
   for(int p:nodes)if(const auto& a=pieces[p];a.base==b && !dozing[a.node]){const V r=a.c-bases[b].at;const double v[3]={r.x,r.y,r.z},i[3]={a.i.x,a.i.y,a.i.z},rr=dot(r,r),s[3][3]={{0,-r.z,r.y},{r.z,0,-r.x},{-r.y,r.x,0}};
    for(int j=0;j<3;j++){X[j][j]+=a.m;X[3+j][3+j]+=i[j]+a.m*rr;for(int k=0;k<3;k++){X[3+j][k]+=a.m*s[j][k];X[k][3+j]+=a.m*s[j][k];X[3+j][3+k]-=a.m*v[j]*v[k];}}}
   const M& I=bases[b].inertia;const double turn[3][3]={{I.x.x,I.y.x,I.z.x},{I.y.x,I.y.y,I.z.y},{I.z.x,I.z.y,I.z.z}};double share=1;
   for(;share>.02;share*=.8){double K[6][6];for(int j=0;j<6;j++)for(int k=0;k<6;k++)K[j][k]=-share*X[j][k]+(share<1?.5:.9)*(j<3?(j==k)*bases[b].mass:k<3?0.:turn[j-3][k-3]);
    bool ok=true;for(int j=0;j<6 && ok;j++){double d=K[j][j];ok=d>0;for(int i=j+1;i<6 && ok;i++){const double f=K[i][j]/d;for(int k=j;k<6;k++)K[i][k]-=f*K[j][k];}}if(ok)break;}
   heavy[b]=share<1;for(auto& row:X)for(double& x:row)x*=1-share;
   if(heavy[b]){const int q=6*block_of[b];for(int j=0;j<6;j++)for(int k=0;k<=j;k++)cell(q+j,q+k)+=X[j][k];}}
  for(int b=0;b<6;b++)if(const int q=6*block_of[b];q>=0){const M& I=bases[b].inertia;for(int j=0;j<3;j++)cell(q+j,q+j)+=bases[b].mass;
   cell(q+3,q+3)+=I.x.x;cell(q+4,q+3)+=I.y.x;cell(q+4,q+4)+=I.y.y;cell(q+5,q+3)+=I.z.x;cell(q+5,q+4)+=I.z.y;cell(q+5,q+5)+=I.z.z;}
  for(int i:pushed){const auto& x=pushes[i];const auto& a=pieces[x.piece];const auto& r=pieces[a.root];const auto& s=signals[x.signal];
   const double hold=still_in(x);if(hold<=0)continue;
   const double much=hold*(s.mean+s.swing*std::sin(6.283185307179586*std::fmod(s.hertz*clock,1.)));
   const V f=r.R*(x.force*much),t=r.R*(x.moment*much)+cross(r.R*(a.centre-r.c),f);double* g=&rhs[6*r.node];g[0]+=h*f.x;g[1]+=h*f.y;g[2]+=h*f.z;g[3]+=h*t.x;g[4]+=h*t.y;g[5]+=h*t.z;}
  typedef double Four __attribute__((vector_size(32)));
  struct Arrow {alignas(32) double x[8];};auto arrow=[](V l,V t,double sign){return Arrow{{sign*l.x,sign*l.y,sign*l.z,sign*t.x,sign*t.y,sign*t.z,0,0}};};
  auto add=[](double (&to)[6][8],const Arrow& down,const Arrow& across,double much){Four a,b;std::memcpy(&a,down.x,32);std::memcpy(&b,down.x+4,32);
   for(int j=0;j<6;j++){const double w=much*across.x[j];const Four f={w,w,w,w};Four u,v;std::memcpy(&u,to[j],32);std::memcpy(&v,to[j]+4,32);u+=a*f;v+=b*f;std::memcpy(to[j],&u,32);std::memcpy(to[j]+4,&v,32);}};
  auto lay=[&](const Line& l,double sign){const Arrow jb=arrow(l.lb,l.tb,1),ja=arrow(l.la,l.ta,-1);const double g=sign*h*l.k,push=sign*h*l.f;
   auto block=[&](int k,const Arrow& j){double* to=&rhs[6*k];for(int x=0;x<6;x++)to[x]+=push*j.x[x];if(g!=0)add(sum.at(k,k).a,j,j,g);};
   if(l.b>=0)block(l.b,jb);
   if(l.a>=0)block(l.a,ja);
   if(l.a>=0 && l.b>=0){const bool up=l.b>l.a;add(sum.at(up?l.b:l.a,up?l.a:l.b).a,up?jb:ja,up?ja:jb,g);}
   if(l.c>=0 || l.d>=0){const Arrow jc=arrow(l.lc,l.tc,1),jd=arrow(l.ld,l.td,-1);const int who[4]={l.b,l.a,l.c,l.d};const Arrow* how[4]={&jb,&ja,&jc,&jd};
    if(l.c>=0)block(l.c,jc);
    if(l.d>=0)block(l.d,jd);
    for(int x=0;x<4;x++)for(int y=0;y<std::max(x,2);y++)if(x>1 && who[x]>=0 && who[y]>=0){const bool up=who[x]>who[y];add(sum.at(up?who[x]:who[y],up?who[y]:who[x]).a,*how[up?x:y],*how[up?y:x],g);}}};
  for(const auto& l:lines)lay(l,1);
  static thread_local std::vector<double> load;load=rhs;sum.solve(rhs.data());
  // Faces push and do not pull. A corner that would only reach the other face within this step holds its piece to that speed; where something else has stopped the piece first
  // the corner would drag it on. Such rows are taken out, with their friction, and the rest is worked out again.
  // Until none is left: a face that still pulled would throw its piece about with an energy that nobody had. Rows only go here and shanks only come, so it ends.
  for(bool all=false;!all;){
  for(;;){static thread_local std::vector<int> drags;drags.clear();
   for(int k:faces){const auto& l=lines[k];if(l.k<=0)continue;const double much=l.f-l.k*along(l,rhs.data());if(much>-1)continue;
    double ease=0;for(int o:{l.b,l.a})if(o>=0 && o<n)ease=std::max(ease,1/pieces[nodes[o]].m);if(-much*h*ease>.01)drags.push_back(k);}
   if(drags.empty())break;
   rhs=load;for(int k:drags)for(int j=k;j<k+3;j++){lay(lines[j],-1);lines[j].f=lines[j].k=0;}
   load=rhs;sum.solve(rhs.data(),true);}
  // Who would run past the hole of his screw within this step meets the shank in it. Asked of the answer and not of the speed before: in a blow the base gains m/s within one step, and a
  // part that is let a millimetre into a shank of 50 MN/m breaks it, with an energy that nobody had.
  {const std::size_t had=lines.size(),blocks_=sum.of.size();shut();
   for(auto& q:seats){auto& s=screws[q.i];if(q.bears || band[q.i]>1)continue;int b=node(s.part),a=node(s.host);auto goes=[&](int k,V r){if(k<0 || dozing[k])return V{};const double* u=&rhs[6*k];return V{u[0],u[1],u[2]}+cross(V{u[3],u[4],u[5]},r);};
    const V in=q.t+s.off,v=goes(b,q.rb)-goes(a,q.ra),then=in+(v-q.axis*dot(v,q.axis))*h;const double r=norm(then);if(r<s.hole+2e-5)continue;
    const V o=then/r;q.bears=true;touch(s.part,s.host);if(b>=0 && dozing[b])b=-1;if(a>=0 && dozing[a])a=-1;row(b,a,o,q.rb,q.ra,-s.rate/(1-s.phi)*(dot(in,o)-s.hole),h*s.rate/(1-s.phi));}
   shut();all=lines.size()==had;if(all)break;
   rhs=load;for(std::size_t j=had;j<lines.size();j++)lay(lines[j],1);
   load=rhs;sum.solve(rhs.data(),sum.of.size()==blocks_);}}
  for(int b=0;b<6;b++)if(const int q=6*block_of[b];q>=0){a0[b]+=V{rhs[q],rhs[q+1],rhs[q+2]}/h;alpha0[b]+=V{rhs[q+3],rhs[q+4],rhs[q+5]}/h;}      // how it moves in this step
  for(const auto& t:touches){V f{},m{},c{};for(int k=t.from;k<t.to;k++){const auto& l=lines[k];const double much=l.f-l.k*along(l,rhs.data());const bool b=l.b>=0;if(!b && l.a<0)continue;f+=(b?l.lb:l.la)*much;m+=(b?l.tb:l.ta)*much;const auto& r=pieces[nodes[b?l.b:l.a]];c=r.c+r.x;}
   if(t.to>t.from){m+=cross(c,f);press(t.b,f,m);if(t.a>=0)press(t.a,-f,-m);}}
  // Move on, and give the bases what changes: they bear these masses as if they were fixed.
  for(int k=0;k<n;k++){auto& p=pieces[nodes[k]];if(dozing[k])continue;
   const double* u=&rhs[6*k];const double* o=&old[6*k];const V v{u[0],u[1],u[2]},w{u[3],u[4],u[5]},dv=(v-V{o[0],o[1],o[2]})/h,dw=(w-V{o[3],o[4],o[5]})/h;
   const V fv=free_v[k],fw=free_w[k];const double lost=.5*(p.m*(dot(fv,fv)-dot(v,v))+dot(fw,p.I*fw)-dot(w,p.I*w));const bool hit=lost>1e-6;if(hit){p.beaten+=lost;p.beats+=!p.hit;}p.hit=hit;      // against the same step with nothing in its way
   auto& b=bases[p.base];const V r=p.c+p.x-b.at;b.force+=extra[k].f-dv*p.m;b.moment+=extra[k].m-cross(r,dv)*p.m-p.I*dw;
   // What the base gains in this step it gives to the piece where that is now, and not where it was built.
   if(const int q=6*block_of[p.base];q>=0){const V go{rhs[q],rhs[q+1],rhs[q+2]},turn{rhs[q+3],rhs[q+4],rhs[q+5]},rb=p.c-b.at;b.force=b.force-cross(turn,p.x)*(p.m/h);
    b.moment=b.moment-((cross(r,go+cross(turn,r))-cross(rb,go+cross(turn,rb)))*p.m+p.I*turn-V{p.i.x*turn.x,p.i.y*turn.y,p.i.z*turn.z})/h;}
   p.v=v;p.w=w;p.x+=v*h;{const V more=(w-spun[k].w)*(.5*h);p.q=normalized(Q{1,more.x,more.y,more.z}*spun[k].q);}p.R=basis(p.q);p.quiet+=h;}
  last_h=h;for(auto& b:bases)b.was=b.w;
  for(auto& t:couples)if(t.count){t.stride=pace(t);t.went+=t.stride*h;}
  for(int b=0;b<6;b++)if(heavy[b]){const double* Y=&rhs[6*block_of[b]];double f[6]{};for(int j=0;j<6;j++)for(int k=0;k<6;k++)f[j]+=spare[b][j][k]*Y[k]/h;bases[b].force=bases[b].force-V{f[0],f[1],f[2]};bases[b].moment=bases[b].moment-V{f[3],f[4],f[5]};}
  ridden.resize(n);for(int k=0;k<n;k++){const auto& r=pieces[nodes[k]];const auto& b=bases[r.base];const double* u=&rhs[6*k];const double* o=&old[6*k];const M back=transpose(r.R);auto& x=ridden[k];x=Base{};x.at=b.at;x.hum=b.hum;
   const V dw=V{u[3]-o[3],u[4]-o[4],u[5]-o[5]}/h,dv=V{u[0]-o[0],u[1]-o[1],u[2]-o[2]}/h;x.alpha=back*(alpha0[r.base]+dw);x.a=back*(a0[r.base]+dv+cross(alpha0[r.base],r.c-b.at)-cross(dw,r.R*(r.c-b.at)));}
  for(int p:riding){const auto& a=pieces[p];if(a.loose || pieces[a.root].node<0)continue;      // it feels what its loose host does
   const Base x=felt(p);if(norm(x.a)+norm(x.hum)+norm(x.alpha)>limit[p] && lets_go(p,x))release(p);}
  auto force=[&](int k){const auto& l=lines[k];return l.f-l.k*along(l,rhs.data());};
  for(auto& q:low)if(q.at>=0){V f{};for(int k=0;k<3;k++)f+=lines[q.at+k].lb*force(q.at+k);auto& b=bases[pieces[q.piece].base];b.force+=f;b.moment+=cross(place(q.piece,q.point)-b.at,f);}
  for(const auto& x:crossings){V f{},g{};for(int k=0;k<3;k++){const double much=force(x.at+k);f+=x.on[k]*much;g+=x.back[k]*much;}
   auto& one=bases[pieces[x.piece].base];one.force+=f;one.moment+=cross(x.p-one.at,f);auto& two=bases[pieces[x.host].base];two.force=two.force-g;two.moment=two.moment-cross(x.q-two.at,g);press_at(x.piece,x.p,f);press_at(x.host,x.q,-g);}
  bool replan=false;
  for(auto& q:seats){auto& s=screws[q.i];const auto& host=pieces[pieces[s.host].root];auto& part=pieces[pieces[s.part].root];const M frame=host.node<0?M{}:host.R;const V axis=frame*s.axis;
   const V d=apart(s);const double z=dot(d,axis);const V t=d-axis*z;const double kf=back_rate(s),kb=s.rate/(1-s.phi);
   auto stir=[&](double slide){if(slide>2e-4*h){part.quiet=0;if(host.node>=0)pieces[pieces[s.host].root].quiet=0;}};
   if(band[q.i]>1){const double grip=s.stick*band[q.i]*s.clamp,k=.7*kf;const V e=d-s.slid;const double size=norm(e);if(k*size>grip){const double slide=size-grip/k;s.slid+=e*(slide/size);stir(slide);}
    if(norm(d)>.03){s.turns=s.clamp=0;replan=true;}continue;}
   const double gap=s.clamp>0?0.:std::max(0.,s.seated()-s.turns)*s.pitch,faces=std::max(0.,s.clamp-kf*z),shank=std::max(0.,s.clamp>0?s.clamp+kb*z:kb*(z-gap));
   const V e=t-s.slid;const double size=norm(e),most=s.stick*faces/(.7*kf);if(size>most){stir(size-most);s.slid+=e*((size-most)/size);knock=std::max(knock,norm(part.v));}
   if(z>1e-6 && s.clamp-kf*z<=0)part.quiet=0;
   const double r=norm(t+s.off);const V bends=follow(s,t,shank)+(r>s.hole?(t+s.off)*(kb*(r-s.hole)/r):V{});const double shear=norm(bends);
   // Shank and thread give way: the hole wears long, the shank stretches, bends, breaks or strips.
   const double pull=shank+0.,load=std::sqrt(pull*pull+3*shear*shear);
   if(load>s.strength()){s.turns=s.clamp=s.good=0;replan=true;part.quiet=0;continue;}
   if(load>s.yield){const double over=(load-shank_flow(s,1-s.good))/kb;if(over>0){if(shear*1.73>pull)s.hole+=over;else s.good=std::max(0.,s.good-over/(s.pitch*s.room));if(s.good<=0){s.turns=s.clamp=0;replan=true;continue;}turn(s,0);}part.quiet=0;}
   s.swing(V{pull,1.73*dot(bends,side_of(s.axis)),1.73*dot(bends,cross(s.axis,side_of(s.axis)))}/s.area);
   if(s.used>=1 || s.turns<=0){s.clamp=0;s.good=s.used>=1?0.:-1.;s.turns=0;replan=true;part.quiet=0;}
  }
  for(int i:tied)if(!idle(node(ties[i].b),node(ties[i].a)))ties[i].load=0;
  for(auto& q:knots){auto& t=ties[q.i];const double f=q.lean>=0?2*std::abs(force(q.lean))/t.bush:std::abs(force(q.at));t.load=std::max(t.load,f);t.most=std::max(t.most,f);if(f>grip(t)){t.gone=true;replan=true;}else if(f>t.yield){const double more=(f-t.yield)/t.rate;t.set+=more;if(t.kind==Tie::ring)t.room+=more;}}
  // Each blow, from nothing and back, takes from the life of the thinnest section.
  for(int i:tied)if(auto& t=ties[i];t.area>0 && !t.gone && !idle(node(t.b),node(t.a))){if(t.load>0)t.peak=std::max(t.peak,t.load);else if(t.peak>0){t.used+=life_used(.5*t.peak/t.area,t.limit,1);t.peak=0;if(t.used>=1){t.gone=true;replan=true;}}}
  // Whether something has come to rest is looked at every 5 ms: each such change is a new sum over everything.
  const bool settling=std::floor(clock/.005)!=std::floor((clock-h)/.005);
  for(int p:nodes){auto& a=pieces[p];if(dozing[a.node])continue;
   const double angle=2*std::sqrt(a.q.x*a.q.x+a.q.y*a.q.y+a.q.z*a.q.z),far=norm(a.x);
   if(a.adrift){                     // half its own size away from where it belongs, it is a body of its own
    const double size=std::sqrt((a.i.x+a.i.y+a.i.z)/a.m);if(far>size || angle>1.5)left.push_back(p);continue;}
   if(rattles(p))a.quiet=0;
   if(!settling || far>.01 || angle>.05 || a.quiet<=0)continue;
   bool firm=true;for(int i:own[p]){const auto& s=screws[i];if(s.holds() && pieces[s.host].there)firm&=s.clamp>0;}
   for(int i:knot[p])firm&=ties[i].kind!=Tie::ring || !ties[i].gone;
   const double once=firm?swing(p):-1;if(once<0 || a.quiet<a.patience*once)continue;
   const int on=holder(p);if(on<0)continue;
   // It follows its host again from where it has come to lie. The hole and what bends remember the way, and so does all else that goes to or from it.
   for(int i:own[p]){auto& s=screws[i];const V d=apart(s),t=d-s.axis*dot(d,s.axis);s.off+=t;s.slid+=-t;s.bent+=-t;s.ease=1;}      // the faces stick afresh
   std::vector<int> mine;for(int q=0;q<int(pieces.size());q++)if(pieces[q].root==p)mine.push_back(q);
   auto with=[&](int q){return std::binary_search(mine.begin(),mine.end(),q);};
   for(int i:tied){auto& t=ties[i];if(with(t.a)!=with(t.b))t.stood=apart(t);}
   for(int i:busy){auto& s=screws[i];if(with(s.part)!=with(s.host))s.stood=apart(s);}
   {const auto& r=pieces[pieces[on].root];const bool rides=r.node>=0;a.way+=a.place(a.centre)-(rides?r.place(a.centre):a.centre);a.turned+=V{a.q.x,a.q.y,a.q.z}*2-(rides?V{r.q.x,r.q.y,r.q.z}*2:V{});}      // the way that its host has gone is not its own
   if(leapt.size()==pieces.size())for(int q:mine)leapt[q]+=far+angle*(norm(middle[q]-a.c)+wide[q]);
   a.loose=false;a.x=a.v=a.w={};a.q={};a.R=M{};a.rested=lived;replan=true;
   for(int q:mine)pieces[q].root=on;      // from here it rides with its host, which may be in motion itself
   for(int i:tied){auto& t=ties[i];if(with(t.a)!=with(t.b))t.stood=t.stood-(apart(t)-t.stood);}
   for(int i:busy){auto& s=screws[i];if(with(s.part)!=with(s.host))s.stood=s.part==p?V{}:s.stood-(apart(s)-s.stood);}
  }
  bear();watch(h);
  if(replan)planned=false;
 }
 // A loose piece that hangs or lies still needs no steps: it goes with its base like a tight one, from where it lies. It is still when it has stayed within half
 // a millimetre for half a second, nothing joined to it goes faster than .1 m/s, and nothing that swings pulls at it by more than .5 m/s2: that wears its screws out though nobody sees it move. What moves it again: such a neighbour, a base that feels otherwise than
 // when it came to rest (over 50 ms by 1 m/s2 or 3 rad/s2, a quarter of what friction holds, at once by 20), something that runs into it, a change of what holds it, or whoever calls rouse().
 std::array<V,6> slow{},slow_turn{};std::vector<char> dozing,pulled;                    // pulled: joined to something quick
 double driven=0;                                       // Hz of the quickest load that swings a loose piece by more than 20 g
 // Teeth, a chain, a face with pressure behind it: what works on a piece at its place does so only as far as it is still in it.
 double still_in(const Push& x)const{if(x.follows)return 1;const auto& a=pieces[x.piece];const auto& r=pieces[a.root];return std::clamp(1-norm(a.way+r.place(a.centre)-a.centre)/engaged,0.,1.);}
 void rouse(){for(auto& w:walks){w.dozes=false;w.still=0;}}
 // Nothing loose falls or is thrown: what is slower than this, or has less than a tenth of a joule, trembles in a heap.
 bool lying()const{if(!planned || walks.size()!=nodes.size())return false;for(std::size_t k=0;k<nodes.size();k++)if(const auto& p=pieces[nodes[k]];!walks[k].dozes && norm(p.v)+norm(p.w)*walks[k].size>.5 && .5*(p.m*dot(p.v,p.v)+dot(p.w,p.I*p.w))>.1)return false;return true;}
 void watch(double h){
  const int n=int(nodes.size());const double part=std::min(1.,h/.05);for(int b=0;b<6;b++){slow[b]+=(bases[b].a-slow[b])*part;slow_turn[b]+=(bases[b].alpha-slow_turn[b])*part;}
  if(int(walks.size())!=n || int(pulled.size())!=n)return;
  static thread_local std::vector<double> swung;swung.assign(n,0);
  for(const auto& x:pushes)if(const double s=std::abs(signals[x.signal].swing);s>0){const int p=x.piece>=0?x.piece:screws[x.screw].part;if(const int k=pieces[p].there?node(p):-1;k>=0)swung[k]+=norm(x.force)*s*(x.piece>=0?still_in(x):1);}
  for(int k=0;k<n;k++){const auto& p=pieces[nodes[k]];swung[k]+=norm(bases[p.base].hum)*p.m;}
  // How fast that which really shakes a piece goes to and fro: all that has a tenth of a share in more than 20 g.
  driven=0;for(int k=0;k<n;k++)if(const auto& p=pieces[nodes[k]];swung[k]>196*p.m && norm(bases[p.base].hum)>20)driven=std::max(driven,bases[p.base].hertz);
  for(const auto& x:pushes)if(const double s=std::abs(signals[x.signal].swing);s>0){const int p=x.piece>=0?x.piece:screws[x.screw].part;if(const int k=pieces[p].there?node(p):-1;k>=0)if(const double m=pieces[nodes[k]].m;swung[k]>196*m && norm(x.force)*s*(x.piece>=0?still_in(x):1)>20*m)driven=std::max(driven,signals[x.signal].hertz);}
  for(int k=0;k<n;k++){auto& w=walks[k];auto& p=pieces[nodes[k]];const auto& b=bases[p.base];
   if(w.dozes){if(w.still<1){w.still+=h;w.felt=slow[p.base];w.felt_turn=slow_turn[p.base];}      // the base settles under what now lies on it
    if(pulled[k] || swung[k]>.5*p.m || norm(p.push-w.blown)>.5*p.m || norm(b.a-w.felt)>20 || norm(b.alpha-w.felt_turn)>20 || norm(slow[p.base]-w.felt)>1 || norm(slow_turn[p.base]-w.felt_turn)>3){w.dozes=false;w.still=0;}continue;}
   w.still+=h;if(astray(k,w.anchor,w.laid)>5e-4){w.anchor=p.x;w.laid=p.q;w.still=0;}
   if(w.still>=.5 && !pulled[k] && swung[k]<=.5*p.m){w.dozes=true;w.blown=p.push;w.felt=slow[p.base];w.felt_turn=slow_turn[p.base];p.v=p.w={};}}
 }
 // How far piece p, with all that sits on it, can go straight along `way` before it meets another piece: `far` comes in as the longest way asked for.
 // An edge that is only just in the way is none: the shapes are exact to a centimetre, and a hand feels its way round.
 void passage(int p,V way,double& far,int& hit){
  if(points.size()!=shapes.size() || of.size()!=pieces.size())survey();
  std::vector<char> goes(pieces.size(),0);goes[p]=1;
  for(int q:order)if(!goes[q] && pieces[q].there && !pieces[q].fixed){for(int i:own[q])goes[q]|=clamps(screws[i]) && goes[screws[i].host];for(const auto& g:nip[q])goes[q]|=nips(g) && (goes[g.a] || goes[g.b]);if((pieces[q].fits || (own[q].empty() && knot[q].empty() && nip[q].empty())) && pieces[q].lies>=0)goes[q]|=goes[pieces[q].lies];}
  for(bool more=true;more;){more=false;for(int i:tied){const auto& t=ties[i];if(!fast(t) || t.kind==Tie::pad || goes[t.a]==goes[t.b])continue;const int q=goes[t.a]?t.b:t.a;if(pieces[q].loose)goes[q]=1,more=true;}}      // what dangles from it
  const V e1=side_of(way),e2=cross(way,e1);
  // Points of one shape against another; the points move by `sign` times the way. What overlaps now may do so as far as it does.
  auto look=[&](int k,int o,double sign){
   const auto& s=shapes[k];const auto& t=shapes[o];if(points[k].empty() || s.kind==Bulk::drawn || t.kind==Bulk::drawn)return;
   const V a=place(s.piece,s.at),b=place(t.piece,t.at),go=way*sign;const double r=norm(s.half)+norm(t.half),along=std::clamp(dot(b-a,go),0.,far);if(norm(b-a-go*along)>r)return;
   const bool in=t.kind==Bulk::hollow;V out;auto thin=[](const Bulk& x){return std::min({x.half.x,x.half.y,x.half.z});};const double feel=in?.01:std::min(.01,.5*std::min(thin(s),thin(t)));
   if(in)for(V q:points[k])if(local(t,place(s.piece,q),out)<0)return;
   for(V q:points[k]){const V at=place(s.piece,q);auto deep=[&](V x){return (in?-1:1)*local(t,x,out);};const double now=std::max(0.,deep(at))+.0005;
    for(double x=0;x<far;){const V on=at+go*x;const double d=deep(on);bool stop=d>now;for(V e:{e1,-e1,e2,-e2})stop=stop && deep(on+e*feel)>now;if(stop){far=x;hit=goes[s.piece]?t.piece:s.piece;break;}x+=std::max(.002,-d);}}};
  for(int m=0;m<int(pieces.size());m++){if(!goes[m] || !pieces[m].there)continue;
   for(int q=0;q<int(pieces.size());q++){if(goes[q] || !pieces[q].there || of[q].empty() || of[m].empty())continue;
    const V a=place(m,middle[m]),b=place(q,middle[q]);const double along=std::clamp(dot(b-a,way),0.,far);if(norm(b-a-way*along)>wide[m]+wide[q])continue;
    for(int k:of[m])for(int o:of[q]){look(k,o,1);look(o,k,-1);}}}
 }
 // Everything that hangs together with loose root p, as one body.
 std::vector<int> company(int p)const{
  std::vector<int> all{p};for(std::size_t k=0;k<all.size();k++){const int r=all[k];auto also=[&](int a,int b){a=pieces[a].root;b=pieces[b].root;const int o=a==r?b:b==r?a:-1;if(o>=0 && o!=r && pieces[o].node>=0 && std::find(all.begin(),all.end(),o)==all.end())all.push_back(o);};
   for(int i:busy)also(screws[i].part,screws[i].host);
   for(int i:tied)if(fast(ties[i]) && ties[i].kind!=Tie::pad)also(ties[i].a,ties[i].b);}
  std::vector<int> out;for(int q=0;q<int(pieces.size());q++)if(pieces[q].there && std::find(all.begin(),all.end(),pieces[q].root)!=all.end())out.push_back(q);
  return out;
 }
};
} // namespace phys
