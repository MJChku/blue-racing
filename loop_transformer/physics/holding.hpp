#pragma once
#include <array>
#include <functional>
#include <vector>
#include "fastening.hpp"
#include "surface.hpp"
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
struct Push {int piece=-1,screw=-1,signal=0;V force{},moment{};bool air=false;};         // per unit of the signal; on a piece about its centre, or on one screw. Air: only while the piece is tight, a loose one gets its own
struct Signal {                                         // a load now, and what it swings by at a rate too fast to follow
 double mean=0,swing=0,hertz=0;
 double sum=0,square=0,rate=0,last=0;                  // what it has done since the last look
};
struct Floor {V at{},up{0,1,0},pace{};};                // the ground below or above a point, as the base sees it: where, which way is up, and how it slips by
struct Base {
 V at{},a{},alpha{},w{},hum{};double hertz=0,phase=0;       // what it feels at the place `at`: acceleration less gravity, 1/s2, 1/s; a hum of a running machine on top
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
   if(root<0 && !a.loose){a.loose=true;a.landed=false;looked=-1;forget(p);}
   if(!a.loose)a.root=root;
   else {a.node=int(nodes.size());nodes.push_back(p);a.m=0;a.c={};loose_count++;}}
  for(int p:order){auto& a=pieces[p];if(!a.there || a.root<0)continue;auto& r=pieces[a.root];if(r.node<0)continue;r.m+=a.mass;r.c+=a.centre*a.mass;}
  for(int p:nodes){auto& r=pieces[p];r.m=std::max(r.m,.005);r.c=r.c/r.m;r.i={};
   const auto& o=had[p];const V arm=o.R*(r.c-o.c);r.x=o.c+o.x+arm-r.c;r.v=o.v+cross(o.w,arm);r.w=o.w;r.q=o.q;r.R=o.R;}
  for(int p:order){auto& a=pieces[p];if(!a.there)continue;auto& r=pieces[a.root];if(r.node<0)continue;const V d=a.centre-r.c;
   r.i+=a.inertia+V{d.y*d.y+d.z*d.z,d.x*d.x+d.z*d.z,d.x*d.x+d.y*d.y}*a.mass;}
  for(int p:nodes){auto& i=pieces[p].i;const double least=1e-4*pieces[p].m;i={std::max(i.x,least),std::max(i.y,least),std::max(i.z,least)};}
  if(heard_of!=pushes.size())hear();
  spread();link();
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
 struct Solved {struct On {int to,channel;V f,m;};struct One {bool good=false;std::vector<double> key;std::vector<Pull> asked;std::vector<On> passed;std::vector<int> count;};std::vector<One> of;};
 Solved solved;
 // All that enters stiffness() and may change: which things hold it, and how stiffly.
 void held_by(int p,std::vector<double>& key)const{
  key.clear();auto of_screw=[&](const Screw& s){key.push_back(clamps(s) && pieces[s.host].there?s.ease:-1);key.push_back(s.rate);};
  for(int i:own[p])of_screw(screws[i]);
  for(int i:knot[p]){const auto& t=ties[i];key.push_back(i);key.push_back(t.gone || !pieces[t.a].there?-1:t.rate);}
  for(const auto& g:nip[p]){key.push_back(nips(g));of_screw(screws[g.screw]);}
 }
 void spread(){
  calm.assign(screws.size(),0);sorted_out=false;auto& on=asked;on.resize(pieces.size());for(auto& x:on)x.clear();solved.of.resize(pieces.size());for(std::size_t i=0;i<screws.size();i++)if(screws[i].part==screws[i].host)parts[i].clear();stale=false;
  const std::size_t wide_=6+signals.size();static thread_local std::vector<int> slot;slot.assign(pieces.size()*wide_,-1);      // where each load stands in the list of each piece
  auto give=[&](int p,int channel,V f,V m){if(pieces[p].fixed)return;int& k=slot[std::size_t(p)*wide_+std::size_t(channel)];if(k<0){k=int(on[p].size());on[p].push_back({channel,f,m});}else{auto& x=on[p][std::size_t(k)];x.f+=f;x.m+=m;}};
  for(const auto& x:pushes)if(x.piece>=0 && pieces[x.piece].there)give(x.piece,6+x.signal,x.force,x.moment);
  for(int n=int(order.size())-1;n>=0;n--){const int p=order[n];auto& a=pieces[p];auto& old=solved.of[p];if(!a.there || a.fixed || a.loose){old.good=false;for(int i:own[p])parts[i].clear();continue;}
   for(int k=0;k<3;k++){const V e{k==0?1.:0.,k==1?1.:0.,k==2?1.:0.};give(p,k,e*-a.mass,{});give(p,3+k,cross(e,a.centre-bases[a.base].at)*-a.mass,-V{e.x*a.inertia.x,e.y*a.inertia.y,e.z*a.inertia.z});}
   auto& list=on[p];static thread_local std::vector<double> now;held_by(p,now);
   if(old.good && old.key==now && std::equal(list.begin(),list.end(),old.asked.begin(),old.asked.end(),[](const Pull& x,const Pull& y){return x.channel==y.channel && x.f.x==y.f.x && x.f.y==y.f.y && x.f.z==y.f.z && x.m.x==y.m.x && x.m.y==y.m.y && x.m.z==y.m.z;})){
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
  a.loose=true;a.landed=false;looked=-1;forget(p);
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
 struct Line {int b,a;V lb,tb,la,ta;double f,k;};       // force f on b along the row, k = h c + h h rate over h
 // due: way that the two pieces must have gone before the point can touch. A point touches the face through which it came: of a box the axis `via` (1 to 3, with
 // its sign; of a cylinder 1 is its side and 2 an end), of drawn metal the plane at `on` with the normal `side`, on whose outside it it was last seen at `from`, after the way `seen`. `sure`: it has touched, and may, see hooks().
 struct Hit {V point;double allow;double due=0;int via=0;V side{},on{},from{};double seen=-1;bool sure=false;};
 struct Pair {int shape,host,node,other;double due=0;bool opened=false,ringed=false;int first=0,count=0;};      // points of `shape` against `host`, on the loose pieces node and other (-1: held, one of them at most)
 std::vector<double> trek,stride,size_of;               // of each loose piece: m that any point of it may have gone, may go in this step, and its farthest point from its centre
 bool met=false;
 struct Low {int node,piece;V point;int at,key;double deep;};      // a point near the ground, its rows, and how far it was below it when its piece came free: that much bears nothing, and it never grows
 std::vector<Low> low;double looked=0;std::function<Floor(int base,V at)> ground;
 std::vector<Line> lines;std::vector<Hit> hits;std::vector<int> busy,tied,first;std::vector<double> A,rhs;std::vector<V> home;std::vector<Q> home_turned;      // home: where each loose piece was when the pairs were chosen
 double knock=0;
 // A corner or panel pressed `d` deep that leaves at the speed `off`: 1 MN/m until it yields at 6 kN (some square centimetres of light alloy sheet or
 // plastic). Beyond that it dents: it resists what comes on, gives nothing back, and the dent stays. Inside it rubs: a stress that lags by 3 ms leaves 20
 // to 30 kg a fifth of their speed after a blow. All three are estimates.
 // `mean` is for the friction: the force after the step, with a piece that gives way as 1/`light` kg would.
 static constexpr double creep=3e-5;                     // m/s below which rubbing faces stick: they give way like a thick oil, slower than anybody sees
 struct Press {double f,k,mean,dent;};
 static Press press(double d,double off,double h,double light){
  constexpr double stiff=1e6,most=6e3,give=most/stiff,lag=.003;const double f=stiff*std::clamp(d,0.,give),c=stiff*(d>0?h+lag:h),all=d>0?f-c*off:stiff*(d-h*off);
  if(all<=0)return d>0?Press{f,f/off,f-f/(1+f/off*h*light),0}:Press{0,0,0,0};      // it does not stick
  if(all<=most)return {d>0?f:stiff*d,c,std::max(0.,(d>0?f:stiff*d)-c*off/(1+c*h*light)),0};
  const double hard=off<0?(most-f)/-off:0;return {f,hard,f-hard*off/(1+hard*h*light),std::max(0.,d-h*off-give)};}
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
 const Surface* metal(int k){if(metals.of.size()!=shapes.size())metals.of.assign(shapes.size(),nullptr);auto& m=metals.of[k];if(!m && shapes[k].kind==Bulk::drawn)m=surfaces().get(shapes[k].metal);return m;}
 V built(int p,V q)const{const auto& r=pieces[pieces[p].root];return r.node<0?q:r.c+transpose(r.R)*(q-r.c-r.x);}      // a place in the axes in which piece p was built
 bool meets(int k,int o)const{const int a=drawn[shapes[k].piece],b=drawn[shapes[o].piece];if(shapes[k].kind==Bulk::hollow || shapes[o].kind==Bulk::hollow)return shapes[k].kind!=Bulk::drawn && shapes[o].kind!=Bulk::drawn;return (a<0 || a==k) && (b<0 || b==o);}      // drawn metal takes the place of the boxes round it, but in a housing
 // Corners and face centres of the shapes, without those that lie inside another shape of the same piece.
 std::vector<std::vector<V>> points;std::vector<std::vector<int>> of;std::vector<V> middle;std::vector<double> wide;std::vector<Pair> pairs;      // the shapes of each piece and a ball round them
 std::vector<V> was;std::vector<Q> was_turned;
 void survey(){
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
 }
 // How far a loose piece is from where it was, at most, anywhere on it.
 double astray(int n,V x,const Q& b)const{const auto& a=pieces[nodes[n]];
  return norm(a.x-x)+size_of[n]*2*std::sqrt((a.q.x-b.x)*(a.q.x-b.x)+(a.q.y-b.y)*(a.q.y-b.y)+(a.q.z-b.z)*(a.q.z-b.z));}
 // Pairs of shapes that could touch while the two pieces stay within a decimetre of where they are now. `both`: also those whose first shape is on
 // another loose piece, when only this one is looked at again.
 // A point near drawn metal knows on which side it is. That is kept as long as both bodies are.
 std::vector<std::array<int,2>> known;bool kept(int k,int o)const{return !known.empty() && shapes[o].kind==Bulk::drawn && std::binary_search(known.begin(),known.end(),std::array<int,2>{k,o});}
 void near_to(int n,bool both){
  const int root=nodes[n];known.clear();for(const auto& q:pairs)if((q.node==n || q.other==n) && shapes[q.host].kind==Bulk::drawn)known.push_back({q.shape,q.host});
  std::sort(known.begin(),known.end());
  for(int p=0;p<int(pieces.size());p++)if(!of[p].empty() && pieces[p].there && pieces[p].root==root)for(int m=0;m<int(pieces.size());m++)beside(p,m,both);
  known.clear();home[n]=pieces[root].x;home_turned[n]=pieces[root].q;
 }
 void beside(int p,int m,bool both){
  if(of[m].empty() || !pieces[m].there || pieces[m].root==pieces[p].root || pieces[m].base!=pieces[p].base)return;
  const V here=place(p,middle[p]),there=place(m,middle[m]);const V d=here-there;const double reach=wide[p]+wide[m]+.25;if(dot(d,d)>reach*reach)return;
  const int n=node(p),other=node(m);
  for(int k:of[p]){const V at=place(p,shapes[k].at);const double r=norm(shapes[k].half)+.25;if(norm(at-there)>r+wide[m])continue;
   for(int o:of[m]){if(!meets(k,o) || norm(at-place(m,shapes[o].at))>r+norm(shapes[o].half))continue;
    if(!points[k].empty() && !kept(k,o))pairs.push_back({k,o,n,other});
    if((both || other<0) && !points[o].empty() && !kept(o,k))pairs.push_back({o,k,other,n});}}      // the corners of what is held poke into what is loose as well
 }
 // After plan(): only a piece that has come free, has come to rest or sits on another body than before looks for neighbours afresh, and only pieces that move
 // against each other are neighbours at all. Two pieces for which nothing has changed keep their points, with the way they have gone and their dents.
 std::vector<int> rode;std::vector<int> stood_at;        // the body on which each piece rode when the pairs were chosen (-1: not there, -2: held, -3: look again), and the number of that body
 void forget(int p){if(p<int(rode.size()))rode[p]=-3;}
 void meet(){
  met=true;const std::size_t n=nodes.size(),all=pieces.size();
  if(points.size()!=shapes.size() || of.size()!=all){survey();rode.clear();}
  if(rode.size()!=all){rode.assign(all,-3);stood_at.assign(all,-1);hits.clear();pairs.clear();}
  static thread_local std::vector<char> fresh;static thread_local std::vector<int> changed,now;fresh.assign(all,0);changed.clear();now.resize(all);
  for(std::size_t p=0;p<all;p++){const auto& a=pieces[p];now[p]=!a.there?-1:pieces[a.root].node>=0?a.root:-2;fresh[p]=now[p]!=rode[p] || (now[p]>=0 && rode[now[p]]!=now[p]);if(fresh[p] && a.there && !of[p].empty())changed.push_back(int(p));}
  static thread_local std::vector<double> went;static thread_local std::vector<V> lay;static thread_local std::vector<Q> lay_turned;went.swap(trek);lay.swap(home);lay_turned.swap(home_turned);
  for(auto* x:{&trek,&stride,&size_of})x->assign(n,0);
  home.assign(n,{});home_turned.assign(n,{});was.assign(n,{});was_turned.assign(n,{});
  for(std::size_t k=0;k<n;k++){const int p=nodes[k];if(fresh[p]){home[k]=pieces[p].x;home_turned[k]=pieces[p].q;}else{const int o=stood_at[p];trek[k]=went[o];home[k]=lay[o];home_turned[k]=lay_turned[o];}}
  for(const auto& s:shapes)if(const int k=node(s.piece);pieces[s.piece].there && k>=0)size_of[k]=std::max(size_of[k],norm(s.at-pieces[pieces[s.piece].root].c)+norm(s.half));
  std::size_t kept=0;for(auto q:pairs){const int p=shapes[q.shape].piece,m=shapes[q.host].piece;if(fresh[p] || fresh[m] || pieces[p].root==pieces[m].root)continue;
   q.node=node(p);q.other=node(m);if(q.ringed){q.ringed=q.opened=false;q.due=0;}pairs[kept++]=q;}      // the ring may have gone
  pairs.resize(kept);
  for(int p=0;p<int(all);p++)if(pieces[p].there && !of[p].empty() && node(p)>=0){if(fresh[p])for(int m=0;m<int(all);m++)beside(p,m,false);else for(int m:changed)beside(p,m,false);}
  rode=now;for(std::size_t p=0;p<all;p++)stood_at[p]=now[p]>=0?pieces[now[p]].node:-1;
 }
 void keep_up(){                                         // the pieces that have left their decimetre look round again
  for(int n=0;n<int(nodes.size());n++)if(astray(n,home[n],home_turned[n])>.1){
   pairs.erase(std::remove_if(pairs.begin(),pairs.end(),[&](const Pair& q){return (q.node==n || q.other==n) && shapes[q.host].kind!=Bulk::drawn;}),pairs.end());near_to(n,true);}
  std::size_t live=0;for(const auto& q:pairs)live+=q.count;
  if(hits.size()>2*live+1000){std::vector<Hit> kept;kept.reserve(live);for(auto& q:pairs){const int at=int(kept.size());kept.insert(kept.end(),hits.begin()+q.first,hits.begin()+q.first+q.count);q.first=at;}hits.swap(kept);}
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
 bool needs(int p,int q)const{                         // whether p was put on q, or on something that was
  static thread_local std::vector<int> down;down={p};for(std::size_t k=0;k<down.size();k++)for(const auto& x:stack)if(x[0]==down[k]){if(x[1]==q)return true;if(std::find(down.begin(),down.end(),x[1])==down.end())down.push_back(x[1]);}
  return false;}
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
  const auto& s=shapes[k];const auto& t=shapes[o];const V at=place(s.piece,s.at),to=place(t.piece,t.at);const double r=norm(s.half),l=norm(t.half);double least=norm(at-to)-r-l;
  const auto* own=metal(k);const auto* other=metal(o);if(other)least=std::max(least,other->far(built(t.piece,at))-r);
  if(own)least=std::max(least,own->far(built(s.piece,to))-l);
  if(least>.02)return least;
  const auto& a=pieces[pieces[s.piece].root];const auto& b=pieces[pieces[t.piece].root];const M R=a.node<0?M{}:a.R,B=b.node<0?M{}:transpose(b.R);const M turn=other?B*R:transpose(t.turn)*(B*R);const V zero=built(t.piece,place(s.piece,V{})),move=other?zero:transpose(t.turn)*(zero-t.at);      // from the axes of the one into those of the other
  double near=1e30;auto ask=[&](V p){const V q=turn*p+move;double d;if(other)d=other->far(q);else{V out;d=-depth(t,q,out);}near=std::min(near,d);};
  for(V p:points[k]){ask(p);if(near<=.02)return near;}
  if(other)for(V p:rims[k]){ask(p);if(near<=.02)return near;}
  return near;}
 // The points of a pair, the first time that it comes close. Shapes that already overlap as built may do so as far as that; where they overlap by more
 // than a centimetre they are too coarse to say anything.
 void open(Pair& q){
  const auto& s=shapes[q.shape];const auto& t=shapes[q.host];q.opened=true;q.first=int(hits.size());V out;
  for(const auto& x:ties)if((x.kind==Tie::ring || x.kind==Tie::bore) && !x.gone && ((x.a==s.piece && x.b==t.piece) || (x.a==t.piece && x.b==s.piece))){q.ringed=true;return;}      // the ring on its rod is where these two meet
  if(t.kind==Bulk::hollow){if(pieces[s.piece].within!=t.piece)return;
   for(V p:points[q.shape])if(depth(t,transpose(t.turn)*(p-t.at),out)<0)return;
   for(V p:points[q.shape])hits.push_back({p,.0005});}
  if(t.kind==Bulk::drawn){const auto* m=metal(q.host);if(!m)return;const bool bears=sits_on(t.piece,s.piece);const V heart=s.at;
   // Which side of the metal a point is on it knows from how it was built, or from where it is when it has gone a way since. A corner that is drawn through a
   // sheet, up to a centimetre, belongs to the side of the rest of its shape and may stay as deep as it is. Drawn farther through, it says nothing.
   auto start=[&](V p){V at,out;Hit x{p,.0005};const V now=built(t.piece,place(s.piece,p));V from=norm(now-p)<.02?p:now;const bool near=from.x==p.x && from.y==p.y && from.z==p.z;
    if(s.kind!=Bulk::drawn && m->far(from)==0 && m->crossing(heart+(from-p),from,at,out)){const double deep=dot(at-from,out);const auto n=m->near(from);if(n.d>.01 || deep>.02 || (bears && near))return;x.allow+=std::max(0.,deep);x.via=1;x.on=at;x.side=out;from=from+out*(std::max(0.,deep)+2e-5);}
    x.from=from;hits.push_back(x);};
   for(V p:points[q.shape])start(p);
   for(V p:rims[q.shape])start(p);}
  // Parts do not overlap, only their shapes do. A piece lies with its corners on what it was put on, up to a centimetre in; the corners of what bears it say nothing
  // there. Two that have nothing to do with each other and whose shapes stand in each other's place by more than that are too coarse to say anything.
  else {const bool bears=sits_on(t.piece,s.piece);if(!sits_on(s.piece,t.piece) && (inside(q.shape,q.host) || inside(q.host,q.shape)))return;
   for(V p:points[q.shape]){const double built=depth(t,transpose(t.turn)*(p-t.at),out);if(built>=(bears?0.:.01))continue;V side;const double now=local(t,place(s.piece,p),side);if(s.kind==Bulk::drawn && now<-.35)continue;hits.push_back({p,std::max({0.,built,now-.006})+.0005});}}      // what is deeper than that already has its dent
  q.count=int(hits.size())-q.first;
 }
 void scan(){                                           // which points of loose pieces come near the ground
  static thread_local std::vector<Low> last;last.swap(low);low.clear();looked=clock;for(std::size_t k=0;k<nodes.size();k++){was[k]=pieces[nodes[k]].x;was_turned[k]=pieces[nodes[k]].q;}if(!ground)return;
  if(points.size()!=shapes.size())survey();
  for(int k=0;k<int(shapes.size());k++){const auto& s=shapes[k];if(points[k].empty() || s.kind==Bulk::drawn || !pieces[s.piece].there || node(s.piece)<0)continue;const int b=pieces[s.piece].base;const V c=place(s.piece,s.at);const auto g=ground(b,c);
   if(dot(c-g.at,g.up)>norm(s.half)+.2)continue;
   const bool landed=pieces[pieces[s.piece].root].landed;int key=k*100;
   for(V p:points[k]){key++;const V q=place(s.piece,p);const auto under=ground(b,q);const double over=dot(q-under.at,under.up);if(over>=.1)continue;
    double deep=landed?0:std::max(0.,-over);if(landed)for(const auto& o:last)if(o.key==key)deep=o.deep;
    low.push_back({node(s.piece),s.piece,p,-1,key,deep});}}
  for(int p:nodes)pieces[p].landed=true;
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
 double along(const Line& l,const double* u)const{double s=0;auto at=[&](int n,V x,V t){const double* v=u+6*n;return x.x*v[0]+x.y*v[1]+x.z*v[2]+t.x*v[3]+t.y*v[4]+t.z*v[5];};
  if(l.b>=0)s+=at(l.b,l.lb,l.tb);
  if(l.a>=0)s-=at(l.a,l.la,l.ta);
  return s;}
 // One step of all loose pieces together: implicit in every elastic member, so that a stiff screw cannot blow up.
 void move(double h){
  // What hangs loose on a base and how the base moves decide each other. If the base heard of it a step late, a heavy piece that swings with it would
  // feed itself. So a base with a mass is part of the same equations: `a0` and `alpha0` are its motion without what loose pieces did to it.
  V a0[6],alpha0[6];
  for(int k=0;k<6;k++){auto& b=bases[k];a0[k]=b.a;alpha0[k]=b.alpha;if(b.mass>0 && dot(b.force,b.force)+dot(b.moment,b.moment)>0){a0[k]=a0[k]-b.force/b.mass;alpha0[k]=alpha0[k]-inverse(b.inertia)*b.moment;}b.force=b.moment={};}
  clock+=h;
  // What is struck and still sits tight is asked before the step whether it stands the blow. If not, it takes part in this very step as a body of its own:
  // else its first instant would go into the base as into a wall.
  struct Blow {int p;V at,f;};static thread_local std::vector<Blow> blows;static thread_local std::vector<std::pair<int,double>> dents;
  again:
  if(!planned)plan();
  if(nodes.empty())return;
  blows.clear();dents.clear();
  if(!met){meet();scan();}
  else {keep_up();bool far=clock-looked>.05;for(int k=0;k<int(nodes.size()) && !far;k++)far=astray(k,was[k],was_turned[k])>.05;if(far)scan();}
  const int n=int(nodes.size());lines.clear();int blocks=n,block_of[6]={-1,-1,-1,-1,-1,-1};for(int p:nodes){const int b=pieces[p].base;if(bases[b].mass>0 && block_of[b]<0)block_of[b]=blocks++;}
  struct Seat {int i;V rb,ra,axis,t,e1,e2,turn;double z;int at;};static thread_local std::vector<Seat> seats;seats.clear();
  auto arm=[&](int p,V at){const auto& r=pieces[pieces[p].root];return r.node<0?V{}:r.R*(at-r.c);};
  touches.clear();auto shut=[&]{if(!touches.empty() && touches.back().to<0)touches.back().to=int(lines.size());};
  auto touch=[&](int b,int a){shut();if(passes(b) || (a>=0 && passes(a)))touches.push_back({b,a,int(lines.size()),-1});};
  for(int i:busy){auto& s=screws[i];if(!s.holds())continue;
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
   const V in=q.t+s.off;const double r=norm(in),ahead=norm(in+pace*h);if(std::max(r,ahead)>s.hole && r>1e-9){const V o=in/r;row(b,a,o,q.rb,q.ra,-kb*std::max(0.,r-s.hole),h*kb);}
   if(pulled){const V bow=q.t-s.bent;const double k=s.bending();const V f=-bow*k;row(b,a,q.e1,q.rb,q.ra,dot(f,q.e1),h*k);row(b,a,q.e2,q.rb,q.ra,dot(f,q.e2),h*k);}
   seats.push_back(q);}
  auto light=[&](int n,V r,V dir){const auto& p=pieces[nodes[n]];const V t=transpose(p.R)*cross(r,dir);return 1/p.m+t.x*t.x/p.i.x+t.y*t.y/p.i.y+t.z*t.z/p.i.z;};      // how easily a point of a piece gives way
  struct Knot {int i,at;V n;double x;int lean=-1;};static thread_local std::vector<Knot> knots;knots.clear();
  for(int i:tied){auto& t=ties[i];if(!fast(t))continue;touch(t.b,t.a);const int b=node(t.b),a=node(t.a);const auto& r=pieces[pieces[t.a].root];const M frame=a<0?M{}:r.R;const V axis=frame*t.axis;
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
  for(int k=0;k<n;k++){const auto& p=pieces[nodes[k]];stride[k]=(norm(p.v)+norm(p.w)*(size_of[k]+.2))*h;}
  for(auto& two:pairs){
   const int a=two.other;const double went=(two.node<0?0:trek[two.node])+(a<0?0:trek[a]),soon=went+(two.node<0?0:stride[two.node])+(a<0?0:stride[a]);if(soon<two.due)continue;
   const auto& s=shapes[two.host];const int piece=shapes[two.shape].piece;const bool in=s.kind==Bulk::hollow;
   if(!two.opened){if(!in){const double gap=clearance(two.shape,two.host);if(gap>std::max(soon-went,.02)){two.due=went+gap;continue;}}open(two);}
   double first=1e30;
   for(int i=two.first;i<two.first+two.count;i++){auto& q=hits[i];if(soon<q.due){first=std::min(first,q.due);continue;}
   V out;const V p=place(piece,q.point);double d;
   if(in){d=-local(s,p,out)-q.allow;out=-out;}
   else{const auto& r=pieces[pieces[s.piece].root];const V at=built(s.piece,p);
    if(s.kind==Bulk::drawn){d=depth(*metal(two.host),q,at,went);out=q.side;if(!q.via){q.due=went-d;first=std::min(first,q.due);continue;}}
    else {d=depth(s,transpose(s.turn)*(at-s.at),out,q.via);out=s.turn*out;}
    d-=q.allow;if(r.node>=0)out=r.R*out;}
   const V v=speed(piece,q.point)-speed(s.piece,s.at)-(a<0?V{}:cross(pieces[pieces[s.piece].root].w,p-place(s.piece,s.at)));
      const double dn=d-h*dot(v,out);q.due=went-d;first=std::min(first,q.due);if(dn<=0 || d>.1)continue;
   if(!q.sure){q.sure=true;if(!in && hooks(two.shape,two.host,q.point)){q.due=1e30;continue;}}
   first=std::min(first,q.due);if(dn<=0 || d>.1)continue;const V rb=arm(piece,q.point),ra=a<0?V{}:p-pieces[pieces[s.piece].root].c-pieces[pieces[s.piece].root].x;const Press on=press(d,dot(v,out),h,two.node<0?light(a,ra,out):light(two.node,rb,out));q.allow+=on.dent;if(on.dent>0)dents.push_back({i,on.dent});
   blows.push_back({piece,p,out*on.mean});blows.push_back({s.piece,p,out*-on.mean});
   touch(piece,s.piece);row(two.node,a,out,rb,ra,on.f,on.k);const V side=v-out*dot(v,out);const double N=on.mean,c=.4*N/std::max(creep,norm(side));
   const V e1=unit(std::abs(out.y)<.9?cross(out,V{0,1,0}):cross(out,V{1,0,0}));row(two.node,a,e1,rb,ra,0,c);row(two.node,a,cross(out,e1),rb,ra,0,c);}
   two.due=first;}
  for(auto& q:low){q.at=-1;const V p=place(q.piece,q.point);const auto g=ground(pieces[q.piece].base,p);const V v=speed(q.piece,q.point)-g.pace;const double in=dot(g.at-p,g.up);q.deep=std::min(q.deep,std::max(0.,in));const double d=in-q.deep,dn=d-h*dot(v,g.up);
   if(dn<=0 || d>.1)continue;
   const Press push=press(d,dot(v,g.up),h,light(q.node,arm(q.piece,q.point),g.up));q.deep+=push.dent;const V rb=arm(q.piece,q.point),side=v-g.up*dot(v,g.up);const double N=push.mean,c=.5*N/std::max(creep,norm(side));      // half its weight in friction on stone (estimate)
   const V e1=unit(cross(g.up,std::abs(g.up.x)<.9?V{1,0,0}:V{0,0,1})),e2=cross(g.up,e1);touch(q.piece,-1);q.at=int(lines.size());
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
  if(freed){for(const auto& x:dents)hits[std::size_t(x.first)].allow-=x.second;goto again;}
  shut();
  // Assemble (M + h K) v = M v0 + h f with a skyline matrix.
  const int N=6*blocks;first.assign(blocks,0);for(int k=0;k<n;k++)first[k]=k;for(auto& l:lines)if(l.a>=0 && l.b>=0){const int lo=std::min(l.a,l.b),hi=std::max(l.a,l.b);first[hi]=std::min(first[hi],lo);}
  static thread_local std::vector<int> start;start.assign(N+1,0);for(int i=0;i<N;i++)start[i+1]=start[i]+(i-6*first[i/6]+1);
  A.assign(start[N],0.);rhs.assign(N,0.);static thread_local std::vector<double*> at_row;at_row.resize(N);for(int i=0;i<N;i++)at_row[i]=&A[start[i]]-6*first[i/6];auto cell=[&](int i,int j)->double&{return at_row[i][j];};
  static thread_local std::vector<double> old;old.resize(N);struct Extra {V f,m;};static thread_local std::vector<Extra> extra;extra.resize(n);static thread_local std::vector<V> free_v,free_w;free_v.resize(n);free_w.resize(n);
  for(int k=0;k<n;k++){auto& p=pieces[nodes[k]];const auto& b=bases[p.base];p.I=p.R*M{{p.i.x,0,0},{0,p.i.y,0},{0,0,p.i.z}}*transpose(p.R);
   const double hum=std::sin(b.phase);const V feel=a0[p.base]+b.hum*hum,r=p.c+p.x-b.at,rb=p.c-b.at,spin=b.w+p.w,cor=cross(b.w,p.v)*2;
   auto there=[&](V at){return feel+cross(alpha0[p.base],at)+cross(b.w,cross(b.w,at));};
   const V Iw=p.I*p.w,round=p.I*cross(b.w,p.w)+cross(spin,p.I*spin),swung=cross(b.w,V{p.i.x*b.w.x,p.i.y*b.w.y,p.i.z*b.w.z});
   const V f=(there(r)+cor)*-p.m+p.R*p.push,t=p.I*(-alpha0[p.base])-round+p.R*p.twist;
   // The base bears the piece as if it sat still where it was built; this is what it feels besides.
   auto& e=extra[k];e.f=p.R*p.push-(cor+there(r)-there(rb))*p.m;e.m=cross(r,p.R*p.push-cor*p.m)+p.R*p.twist-(cross(r,there(r))-cross(rb,there(rb)))*p.m-round+swung-(p.I*alpha0[p.base]-V{p.i.x*alpha0[p.base].x,p.i.y*alpha0[p.base].y,p.i.z*alpha0[p.base].z});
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
   for(int p:nodes)if(const auto& a=pieces[p];a.base==b){const V r=a.c-bases[b].at;const double v[3]={r.x,r.y,r.z},i[3]={a.i.x,a.i.y,a.i.z},rr=dot(r,r),s[3][3]={{0,-r.z,r.y},{r.z,0,-r.x},{-r.y,r.x,0}};
    for(int j=0;j<3;j++){X[j][j]+=a.m;X[3+j][3+j]+=i[j]+a.m*rr;for(int k=0;k<3;k++){X[3+j][k]+=a.m*s[j][k];X[k][3+j]+=a.m*s[j][k];X[3+j][3+k]-=a.m*v[j]*v[k];}}}
   const M& I=bases[b].inertia;const double turn[3][3]={{I.x.x,I.y.x,I.z.x},{I.y.x,I.y.y,I.z.y},{I.z.x,I.z.y,I.z.z}};double share=1;
   for(;share>.02;share*=.8){double K[6][6];for(int j=0;j<6;j++)for(int k=0;k<6;k++)K[j][k]=-share*X[j][k]+(share<1?.5:.9)*(j<3?(j==k)*bases[b].mass:k<3?0.:turn[j-3][k-3]);
    bool ok=true;for(int j=0;j<6 && ok;j++){double d=K[j][j];ok=d>0;for(int i=j+1;i<6 && ok;i++){const double f=K[i][j]/d;for(int k=j;k<6;k++)K[i][k]-=f*K[j][k];}}if(ok)break;}
   heavy[b]=share<1;for(auto& row:X)for(double& x:row)x*=1-share;
   if(heavy[b]){const int q=6*block_of[b];for(int j=0;j<6;j++)for(int k=0;k<=j;k++)cell(q+j,q+k)+=X[j][k];}}
  for(int b=0;b<6;b++)if(const int q=6*block_of[b];q>=0){const M& I=bases[b].inertia;for(int j=0;j<3;j++)cell(q+j,q+j)+=bases[b].mass;
   cell(q+3,q+3)+=I.x.x;cell(q+4,q+3)+=I.y.x;cell(q+4,q+4)+=I.y.y;cell(q+5,q+3)+=I.z.x;cell(q+5,q+4)+=I.z.y;cell(q+5,q+5)+=I.z.z;}
  for(int i:pushed){const auto& x=pushes[i];const auto& a=pieces[x.piece];const auto& r=pieces[a.root];const auto& s=signals[x.signal];const double much=s.mean+s.swing*std::sin(6.283185307179586*std::fmod(s.hertz*clock,1.));
   const V f=r.R*(x.force*much),t=r.R*(x.moment*much)+cross(r.R*(a.centre-r.c),f);double* g=&rhs[6*r.node];g[0]+=h*f.x;g[1]+=h*f.y;g[2]+=h*f.z;g[3]+=h*t.x;g[4]+=h*t.y;g[5]+=h*t.z;}
  for(auto& l:lines){double jb[6]={l.lb.x,l.lb.y,l.lb.z,l.tb.x,l.tb.y,l.tb.z},ja[6]={-l.la.x,-l.la.y,-l.la.z,-l.ta.x,-l.ta.y,-l.ta.z};const double g=h*l.k;
   auto block=[&](int k,const double* j){double* to=&rhs[6*k];for(int x=0;x<6;x++){const double y=g*j[x];double* r=at_row[6*k+x]+6*k;for(int z=0;z<=x;z++)r[z]+=y*j[z];to[x]+=h*l.f*j[x];}};
   if(l.b>=0)block(l.b,jb);
   if(l.a>=0)block(l.a,ja);
   if(l.a>=0 && l.b>=0){const bool up=l.b>l.a;const int hi=up?l.b:l.a,lo=up?l.a:l.b;const double* x=up?jb:ja;const double* y=up?ja:jb;for(int i=0;i<6;i++){double* r=at_row[6*hi+i]+6*lo;const double w=g*x[i];for(int j=0;j<6;j++)r[j]+=w*y[j];}}}
  for(int i=0;i<N;i++){const int fi=6*first[i/6];double* ri=&A[start[i]]-fi;
   for(int j=fi;j<i;j++){const int fj=6*first[j/6];const double* rj=&A[start[j]]-fj;double s=ri[j];for(int k=std::max(fi,fj);k<j;k++)s-=ri[k]*rj[k];ri[j]=s*rj[j];}      // the diagonal holds 1/l
   double s=ri[i];for(int k=fi;k<i;k++)s-=ri[k]*ri[k];ri[i]=1/std::sqrt(std::max(s,1e-12));}
  for(int i=0;i<N;i++){const int fi=6*first[i/6];const double* ri=&A[start[i]]-fi;double s=rhs[i];for(int k=fi;k<i;k++)s-=ri[k]*rhs[k];rhs[i]=s*ri[i];}
  for(int i=N-1;i>=0;i--){const int fi=6*first[i/6];const double* ri=&A[start[i]]-fi;rhs[i]*=ri[i];for(int k=fi;k<i;k++)rhs[k]-=ri[k]*rhs[i];}
  for(int b=0;b<6;b++)if(const int q=6*block_of[b];q>=0){a0[b]+=V{rhs[q],rhs[q+1],rhs[q+2]}/h;alpha0[b]+=V{rhs[q+3],rhs[q+4],rhs[q+5]}/h;}      // how it moves in this step
  for(const auto& t:touches){V f{},m{},c{};for(int k=t.from;k<t.to;k++){const auto& l=lines[k];const double much=l.f-l.k*along(l,rhs.data());const bool b=l.b>=0;f+=(b?l.lb:l.la)*much;m+=(b?l.tb:l.ta)*much;const auto& r=pieces[nodes[b?l.b:l.a]];c=r.c+r.x;}
   if(t.to>t.from){m+=cross(c,f);press(t.b,f,m);if(t.a>=0)press(t.a,-f,-m);}}
  // Move on, and give the bases what changes: they bear these masses as if they were fixed.
  for(int k=0;k<n;k++){auto& p=pieces[nodes[k]];const double* u=&rhs[6*k];const double* o=&old[6*k];const V v{u[0],u[1],u[2]},w{u[3],u[4],u[5]},dv=(v-V{o[0],o[1],o[2]})/h,dw=(w-V{o[3],o[4],o[5]})/h;
   const V fv=free_v[k],fw=free_w[k];const double lost=.5*(p.m*(dot(fv,fv)-dot(v,v))+dot(fw,p.I*fw)-dot(w,p.I*w));const bool hit=lost>1e-6;if(hit){p.beaten+=lost;p.beats+=!p.hit;}p.hit=hit;      // against the same step with nothing in its way
   auto& b=bases[p.base];const V r=p.c+p.x-b.at;b.force+=extra[k].f-dv*p.m;b.moment+=extra[k].m-cross(r,dv)*p.m-p.I*dw;
   p.v=v;p.w=w;trek[k]+=(norm(v)+norm(w)*(size_of[k]+.2))*h;p.x+=v*h;p.q=normalized(Q{1,w.x*h*.5,w.y*h*.5,w.z*h*.5}*p.q);p.R=basis(p.q);p.quiet+=h;}
  for(int b=0;b<6;b++)if(heavy[b]){const double* Y=&rhs[6*block_of[b]];double f[6]{};for(int j=0;j<6;j++)for(int k=0;k<6;k++)f[j]+=spare[b][j][k]*Y[k]/h;bases[b].force=bases[b].force-V{f[0],f[1],f[2]};bases[b].moment=bases[b].moment-V{f[3],f[4],f[5]};}
  ridden.resize(n);for(int k=0;k<n;k++){const auto& r=pieces[nodes[k]];const auto& b=bases[r.base];const double* u=&rhs[6*k];const double* o=&old[6*k];const M back=transpose(r.R);auto& x=ridden[k];x=Base{};x.at=b.at;x.hum=b.hum;
   const V dw=V{u[3]-o[3],u[4]-o[4],u[5]-o[5]}/h,dv=V{u[0]-o[0],u[1]-o[1],u[2]-o[2]}/h;x.alpha=back*(alpha0[r.base]+dw);x.a=back*(a0[r.base]+dv+cross(alpha0[r.base],r.c-b.at)-cross(dw,r.R*(r.c-b.at)));}
  for(int p:riding){const auto& a=pieces[p];if(a.loose || pieces[a.root].node<0)continue;      // it feels what its loose host does
   const Base x=felt(p);if(norm(x.a)+norm(x.hum)+norm(x.alpha)>limit[p] && lets_go(p,x))release(p);}
  auto force=[&](int k){const auto& l=lines[k];return l.f-l.k*along(l,rhs.data());};
  for(auto& q:low)if(q.at>=0){V f{};for(int k=0;k<3;k++)f+=lines[q.at+k].lb*force(q.at+k);auto& b=bases[pieces[q.piece].base];b.force+=f;b.moment+=cross(place(q.piece,q.point)-b.at,f);}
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
  for(int i:tied)ties[i].load=0;
  for(auto& q:knots){auto& t=ties[q.i];const double f=q.lean>=0?2*std::abs(force(q.lean))/t.bush:std::abs(force(q.at));t.load=std::max(t.load,f);t.most=std::max(t.most,f);if(f>grip(t)){t.gone=true;replan=true;}else if(f>t.yield){const double more=(f-t.yield)/t.rate;t.set+=more;if(t.kind==Tie::ring)t.room+=more;}}
  // Each blow, from nothing and back, takes from the life of the thinnest section.
  for(int i:tied)if(auto& t=ties[i];t.area>0 && !t.gone){if(t.load>0)t.peak=std::max(t.peak,t.load);else if(t.peak>0){t.used+=life_used(.5*t.peak/t.area,t.limit,1);t.peak=0;if(t.used>=1){t.gone=true;replan=true;}}}
  for(int p:nodes){auto& a=pieces[p];const double angle=2*std::sqrt(a.q.x*a.q.x+a.q.y*a.q.y+a.q.z*a.q.z),far=norm(a.x);
   if(a.adrift){                     // half its own size away from where it belongs, it is a body of its own
    const double size=std::sqrt((a.i.x+a.i.y+a.i.z)/a.m);if(far>size || angle>1.5)left.push_back(p);continue;}
   if(rattles(p))a.quiet=0;
   if(far>.01 || angle>.05 || a.quiet<=0)continue;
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
   a.loose=false;a.x=a.v=a.w={};a.q={};a.R=M{};a.rested=lived;replan=true;
   for(int q:mine)pieces[q].root=on;      // from here it rides with its host, which may be in motion itself
   for(int i:tied){auto& t=ties[i];if(with(t.a)!=with(t.b))t.stood=t.stood-(apart(t)-t.stood);}
   for(int i:busy){auto& s=screws[i];if(with(s.part)!=with(s.host))s.stood=s.part==p?V{}:s.stood-(apart(s)-s.stood);}
  }
  bear();
  if(replan)planned=false;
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
