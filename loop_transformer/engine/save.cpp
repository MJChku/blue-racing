// A whole world as bytes, and back. What happens next depends on nothing else, so a loaded world goes on exact to the bit.
// The road is not in the bytes, only its fingerprint: a world with another road refuses them. Header, version and checksum are added in __init__.py.
// The bytes are the memory of this build of the engine. They are for one's own files: a row that was altered on purpose is not caught.
#include <stdexcept>
#include <type_traits>
#include "internal.hpp"
namespace {
// Everything that is copied as it lies in memory.
template<class T> constexpr bool plain=std::is_trivially_copyable<T>::value;
static_assert(plain<Corner> && plain<Joint> && plain<Body> && plain<Rotor> && plain<Channel> && plain<Road> && plain<Sky> &&
 plain<RailPost> && plain<CollisionPatch> && plain<TreadContact> && plain<Event> && plain<Clock> && plain<Spec> && plain<Hands> && plain<Feel>);
// A new field of the world changes its size: then add it to `loose_fields` or to the vectors below, and here.
// `refits` stays out: it only saves time, and starts empty.
struct Known {Refits o;Clock a;double b;std::shared_ptr<const Track> f;Sky g;std::vector<Car> h;std::vector<RailPost> i;std::vector<CollisionPatch> j;
 std::array<Event,512> k;int l,m;std::vector<TreadContact> n;};
static_assert(sizeof(Known)==sizeof(World));
template<class B,class F> bool beside_fields(B& q,F&& f){return f(q.p) && f(q.m) && f(q.couple) && f(q.zero) && f(q.due) && f(q.looked) && f(q.ringed) && f(q.spared) && f(q.dent) && f(q.felt_at) && f(q.away) && f(q.bunch) && f(q.pairs) && f(q.patches) && f(q.hits) && f(q.dues) && f(q.felt);}
// What the parts of a car are held by, field after field in the order in which they stand, but for the ground, which is only there within a step.
template<class H,class F> bool holding_fields(H& h,F&& f){
 return f(h.pieces) && f(h.screws) && f(h.ties) && f(h.stack) && f(h.shapes) && f(h.pushes) && f(h.signals) && f(h.bases) && f(h.planned) && f(h.loose_count) && f(h.clock) && f(h.asked) && f(h.stale) &&
  f(h.parts) && f(h.order) && f(h.nodes) && f(h.own) && f(h.knot) && f(h.hung) && f(h.nip) && f(h.band) && f(h.limit) && f(h.weak) && f(h.riding) && f(h.look) && f(h.long_look) && f(h.looks) && f(h.calm) &&
  f(h.awake) && f(h.sorted_out) && f(h.lived) && f(h.solved) && f(h.tufts) && f(h.rim_tufts) && f(h.between) && f(h.bunches) && f(h.couples) && f(h.besides) && f(h.coupled) && f(h.crossed) && f(h.holes) && f(h.spare_couples) && f(h.spare_bunches) && f(h.leaving) && f(h.ends) && f(h.rings) && f(h.walks) &&
  f(h.met) && f(h.low) && f(h.ground) && f(h.above) && f(h.ground_near) && f(h.lines) && f(h.busy) && f(h.tied) && f(h.rhs) && f(h.knock) && f(h.left) && f(h.pushed) && f(h.metals) &&
  f(h.drawn) && f(h.rims) && f(h.points) && f(h.of) && f(h.middle) && f(h.wide) && f(h.shelter) && f(h.free_then) && f(h.next_to) && f(h.heart) && f(h.ball) && f(h.on_base) && f(h.widest) && f(h.rode) && f(h.stood_at) && f(h.leapt) && f(h.under_all) &&
  f(h.under_of) && f(h.strays) && f(h.heard) && f(h.steps) && f(h.heard_of) && f(h.burden) && f(h.laden) && f(h.rank) && f(h.touches) && f(h.ridden) && f(h.crossings) && f(h.turn_) && f(h.last_h) && f(h.slow) &&
  f(h.slow_turn) && f(h.dozing) && f(h.pulled) && f(h.driven);
}
template<class H,class F> bool held_fields(H& a,F&& f){
 return f(a.h) && f(a.rows) && f(a.seats) && f(a.knobs) && f(a.machine) && f(a.rows_of) && f(a.lid) && f(a.want) && f(a.panel) && f(a.touched) && f(a.lent) && f(a.before_v) && f(a.before_w) && f(a.after_v) && f(a.after_w) && f(a.started) &&
  f(a.wait) && f(a.fresh) && f(a.owed) && f(a.shaken) && f(a.blow) && f(a.air) && f(a.given) && f(a.last) && f(a.grips) && f(a.regrip) && f(a.asleep) && f(a.calm) && f(a.still);
}
template<class L,class F> bool look_fields(L& l,F&& f){return f(l.on) && f(l.n) && f(l.seconds);}
template<class R,class F> bool row_fields(R& r,F&& f){return f(r.screws) && f(r.data);}
template<class D,class F> bool debris_fields(D& d,F&& f){return f(d.b) && f(d.part) && f(d.centre) && f(d.inertia) && f(d.half) && f(d.counted) && f(d.path) && f(d.sails) && f(d.placed) && f(d.ground) && f(d.over) && f(d.anchor) && f(d.laid) && f(d.air) && f(d.still) && f(d.rests) && f(d.under) && f(d.up);}
// Walks through the fields and sees that none is left out: each one begins where the one before it ends, but for the gap that its type asks for.
struct Whole {
 std::size_t at;template<class T> bool operator()(const T& v){const std::size_t p=reinterpret_cast<std::size_t>(&v),due=(at+alignof(T)-1)/alignof(T)*alignof(T);at=p+sizeof v;return p==due;}
 template<class T> bool ends(const T& all)const{return (at+alignof(T)-1)/alignof(T)*alignof(T)==reinterpret_cast<std::size_t>(&all)+sizeof all;}
};
template<class T,class W> bool whole(const T& v,W&& walk){Whole w{reinterpret_cast<std::size_t>(&v)};return walk(v,w) && w.ends(v);}
bool nothing_left_out(){
 const Holdings a{};const Debris d{};const ScrewRow r{};
 return whole(a,[](auto& v,auto& f){return held_fields(v,f);}) && whole(a.h,[](auto& v,auto& f){return holding_fields(v,f);}) && whole(a.h.look,[](auto& v,auto& f){return look_fields(v,f);}) &&
  whole(d,[](auto& v,auto& f){return debris_fields(v,f);}) && whole(r,[](auto& v,auto& f){return row_fields(v,f);});
}
template<class W,class F> bool loose_fields(W& w,F&& f){
 return f(w.clock) && f(w.flow_time) && f(w.sky) && f(w.events) && f(w.first) && f(w.count);
}
struct Out {
 unsigned char* at;long room,used=0;
 void bytes(const void* p,std::size_t n){if(at && used+long(n)<=room)std::memcpy(at+used,p,n);used+=long(n);}
 template<class T> bool operator()(const T& v){static_assert(plain<T>);bytes(&v,sizeof v);return true;}
 template<class T> void row(const std::vector<T>& v){(*this)(std::uint64_t(v.size()));if(!v.empty())bytes(v.data(),v.size()*sizeof(T));}
 template<class T> bool operator()(const std::vector<T>& v){if constexpr(plain<T>)row(v);else{(*this)(std::uint64_t(v.size()));for(const auto& x:v)(*this)(x);}return true;}
 template<class T,std::size_t n> bool operator()(const std::array<T,n>& v){if constexpr(plain<T>)bytes(&v,sizeof v);else for(const auto& x:v)(*this)(x);return true;}
 template<class A,class B> bool operator()(const std::pair<A,B>& v){return (*this)(v.first) && (*this)(v.second);}
 bool operator()(const std::function<Floor(int,V)>&){return true;}
 bool operator()(const std::function<double(int,V)>&){return true;}
 bool operator()(const std::function<Floor(int,V,V&,V&,V&)>&){return true;}
 bool operator()(const Holding::Solved&){return true;}      // only saves time, and starts empty
 bool operator()(const Holding::Metals&){return true;}      // where the surfaces are in this process
 bool operator()(const Holding& h){return holding_fields(h,*this);}
 bool operator()(const Holding::Beside& q){return beside_fields(q,*this);}
 bool operator()(const Holding::Look& l){return look_fields(l,*this);}
 bool operator()(const ScrewRow& r){return row_fields(r,*this);}
 bool operator()(const Holdings& a){return held_fields(a,*this);}
 bool operator()(const Debris& d){(*this)(std::uint32_t(d.ground.profile!=nullptr));Debris e=d;e.ground.profile=e.ground.wild=nullptr;return debris_fields(static_cast<const Debris&>(e),*this);}
};
struct In {
 const unsigned char* at;std::size_t left;
 bool bytes(void* p,std::size_t n){if(n>left)return false;std::memcpy(p,at,n);at+=n;left-=n;return true;}
 template<class T> bool operator()(T& v){static_assert(plain<T>);return bytes(&v,sizeof v);}
 template<class T> bool row(std::vector<T>& v){
  std::uint64_t n;if(!(*this)(n) || n>left/sizeof(T))return false;
  v.clear();for(std::uint64_t i=0;i<n;i++){alignas(T) unsigned char raw[sizeof(T)]{};bytes(raw,sizeof(T));v.push_back(*reinterpret_cast<const T*>(raw));}
  return true;
 }
 template<class T> bool operator()(std::vector<T>& v){
  if constexpr(plain<T>)return row(v);
  else{std::uint64_t n;if(!(*this)(n) || n>left)return false;v.clear();for(std::uint64_t i=0;i<n;i++){v.emplace_back();if(!(*this)(v.back()))return false;}return true;}}
 template<class T,std::size_t n> bool operator()(std::array<T,n>& v){if constexpr(plain<T>)return bytes(&v,sizeof v);else{for(auto& x:v)if(!(*this)(x))return false;return true;}}
 template<class A,class B> bool operator()(std::pair<A,B>& v){return (*this)(v.first) && (*this)(v.second);}
 bool operator()(std::function<Floor(int,V)>&){return true;}
 bool operator()(std::function<double(int,V)>&){return true;}
 bool operator()(std::function<Floor(int,V,V&,V&,V&)>&){return true;}
 bool operator()(Holding::Solved& s){s.of.clear();s.pushes.clear();return true;}
 bool operator()(Holding::Metals& m){m.of.clear();return true;}
 bool operator()(Holding& h){return holding_fields(h,*this);}
 bool operator()(Holding::Beside& q){return beside_fields(q,*this);}
 bool operator()(Holding::Look& l){return look_fields(l,*this);}
 bool operator()(ScrewRow& r){return row_fields(r,*this);}
 bool operator()(Holdings& a){return held_fields(a,*this);}
 const Track* road=nullptr;
 bool operator()(Debris& d){std::uint32_t on;if(!(*this)(on) || !debris_fields(d,*this))return false;d.ground.profile=on?road:nullptr;d.ground.wild=d.placed && road && road->land?road:nullptr;return true;}
};
std::uint64_t fingerprint(const Track& t){
 std::uint64_t h=14695981039346656037ull;
 auto add=[&](double x){unsigned char b[8];std::memcpy(b,&x,8);for(auto c:b)h=(h^c)*1099511628211ull;};
 add(t.course);add(double(t.stations.size()));add(t.land?1:0);
 for(const auto& s:t.stations)for(double x:{s.line,s.bank,s.half,s.rail[0],s.rail[1],s.lane,s.p.x,s.p.y,s.p.z,s.bend,s.slope})add(x);
 return h;
}
// A car but for its setup, the parts that fell off it and what holds the others: three stretches of memory.
struct Stretch {std::size_t from,size;};
std::array<Stretch,3> body_of(const Car& c){
 auto place=[&](const void* p){return std::size_t(static_cast<const unsigned char*>(p)-reinterpret_cast<const unsigned char*>(&c));};
 const std::size_t a=place(&c.setup)+sizeof c.setup,b=place(&c.debris),d=place(&c.held);
 if(!(a<=b && b<d))throw std::logic_error("order of the fields");
 return {{{a,b-a},{b+sizeof c.debris,d-b-sizeof c.debris},{d+sizeof c.held,sizeof(Car)-d-sizeof c.held}}};
}
}
extern "C" {
long world_save(const World* w,unsigned char* out,long room){
 static const bool known=nothing_left_out();if(!w || !known)return -1;
 try{
  Out o{out,room};o(fingerprint(*w->track));loose_fields(*w,o);o.row(w->posts);o.row(w->patches);o.row(w->tread_contacts);
  std::vector<const Build*> setups;std::vector<std::uint32_t> which;
  for(const auto& c:w->cars){auto p=std::find(setups.begin(),setups.end(),c.setup.get());which.push_back(std::uint32_t(p-setups.begin()));if(p==setups.end())setups.push_back(c.setup.get());}
  o(std::uint64_t(setups.size()));for(auto s:setups)o(s->s);
  o(std::uint64_t(w->cars.size()));
  for(std::size_t i=0;i<w->cars.size();i++){
   const auto& c=w->cars[i];o(which[i]);o(std::uint32_t(c.road.profile!=nullptr));
   Road road=c.road;road.profile=road.wild=nullptr;o(road);
   const auto place=std::size_t(reinterpret_cast<const unsigned char*>(&c.road)-reinterpret_cast<const unsigned char*>(&c));
   for(auto part:body_of(c)){
    // The road beneath the car holds an address of this process. It went ahead without it.
    std::vector<unsigned char> raw(part.size);std::memcpy(raw.data(),reinterpret_cast<const unsigned char*>(&c)+part.from,part.size);
    if(place>=part.from && place<part.from+part.size)std::memset(raw.data()+place-part.from,0,sizeof(Road));
    o.bytes(raw.data(),raw.size());
   }
   o(c.debris);o(c.held);
  }
  return o.used;
 }catch(...){return -1;}
}
// 0, or -1: not such bytes, -2: another road. The world stays as it was unless all went well.
int world_load(World* w,const unsigned char* data,long size){
 if(!w || !data || size<0)return -1;
 try{
  In in{data,std::size_t(size)};std::uint64_t mark,n;World next;next.track=w->track;in.road=w->track.get();
  if(!in(mark))return -1;
  if(mark!=fingerprint(*w->track))return -2;
  if(!loose_fields(next,in) || !in.row(next.posts) || !in.row(next.patches) || !in.row(next.tread_contacts) || !in(n) || n>in.left/sizeof(Spec))return -1;
  std::vector<std::shared_ptr<const Build>> setups;
  for(std::uint64_t i=0;i<n;i++){Spec s;in(s);if(!valid_spec(reinterpret_cast<const double*>(&s)))return -1;setups.push_back(std::make_shared<Build>(s));}
  if(!in(n) || n>in.left/sizeof(Corner))return -1;
  for(std::uint64_t i=0;i<n;i++){
   std::uint32_t which,on_road;Road road;
   if(!in(which) || !in(on_road) || !in(road) || which>=setups.size())return -1;
   next.cars.emplace_back(setups[which]);Car& c=next.cars.back();
   for(auto part:body_of(c))if(!in.bytes(reinterpret_cast<unsigned char*>(&c)+part.from,part.size))return -1;
   c.road=road;c.road.profile=on_road?next.track.get():nullptr;c.road.wild=next.track->land?next.track.get():nullptr;
   if(!in(c.debris) || !in(c.held))return -1;
  }
  if(in.left)return -1;
  *w=std::move(next);return 0;
 }catch(...){return -1;}
}
}
