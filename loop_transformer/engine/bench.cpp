// The car standing in the garage. Hands turn its screws and pull at its parts; everything else is the state and the solver of holding.cpp. Nothing here
// knows what a part is, and nothing decides that a part is off: it is where hands, screws, contact and gravity leave it.
#include "internal.hpp"
#include "shop.hpp"
using phys::Screw;using phys::Tie;
static Car* on_bench(World* w,int i){if(!w || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active || !w->cars[i].held.any())return nullptr;w->cars[i].calm=0;return &w->cars[i];}      // work on it wakes a wreck that lay
static bool finite3(const double* r){return r && std::isfinite(r[0]) && std::isfinite(r[1]) && std::isfinite(r[2]);}
static void put(double* o,std::initializer_list<double> x){if(o)for(double v:x)*o++=v;}
// How far the hole of a part stands off the thread, along the screw: more than what the faces give.
static double lifted(const phys::Holding& h,const Screw& s){const auto& r=h.pieces[h.pieces[s.host].root];const double z=dot(h.apart(s),(r.node<0?M{}:r.R)*s.axis);return z>2e-5?z:0;}
// The joints as their screws stand now. On the bench somebody repairs them: what was open closes again.
static void fasten(Car& c){for(const auto& r:c.held.rows){const int j=int(r.data.joint);if(c.joints[j].broken && c.hold_joint(j).strength>0){c.joints[j].broken=false;c.held.last[j]={};}}c.hold_joints(false);}
static void changed(Car& c){auto& a=c.held;a.asleep=false;a.calm=0;a.regrip=true;a.h.planned=false;}

namespace bench __attribute__((visibility("default"))) {
static Screw* mine(const World* w,int i,int k){Car* c=on_bench(const_cast<World*>(w),i);return c && k>=0 && k<int(c->held.h.screws.size())?&c->held.h.screws[k]:nullptr;}
int screws(const World* w,int i){const Car* c=on_bench(const_cast<World*>(w),i);return c?int(c->held.h.screws.size()):0;}
const Screw* screw(const World* w,int i,int k){return mine(w,i,k);}
phys::Pull turn(World* w,int i,int k,double moment,double most,double lift){
 Screw* s=mine(w,i,k);if(!s || !std::isfinite(moment) || !(most>=0) || !(lift>=0))return {};
 const int was=s->mark;const double clamp=s->clamp,borne=std::max(s->clamp,s->pressed);const auto o=phys::pull(*s,moment,most,lift);
 if(s->mark==was)return o;
 if(clamp>0 && s->clamp<=0)s->bed=s->done=0;      // the faces are apart: when they meet again they flatten each other anew
 auto& c=w->cars[i];if(s->gives>0 && s->clamp>borne)for(auto& q:c.held.h.screws)if(&q!=s && q.part==s->part && q.host==s->host){const double lost=phys::gasket_takes(*s,q,borne);if(lost>0)phys::flattened(q,lost);}
 changed(c);return o;
}
bool bite(World* w,int i,int k,double turns,double lean){
 Screw* s=mine(w,i,k);if(!s || s->turns>0 || s->good<=0 || !(turns>0) || !(lean>=0) || !there(w,i,s->part) || !there(w,i,s->host))return false;
 s->bed=s->done=0;s->slid=s->bent=s->shift={};s->ease=1;phys::bite(*s,turns,lean);changed(w->cars[i]);return true;
}
bool treat(World* w,int i,int k,double rub,double locked){
 Screw* s=mine(w,i,k);if(!s || !std::isfinite(rub) || !(locked<=1) || rub>5)return false;
 if(rub>0)s->rub=rub;
 if(locked>=0)s->locked=locked;
 s->mark++;return true;
}
bool fresh(World* w,int i,int k){
 Screw* s=mine(w,i,k);if(!s || s->holds())return false;
 s->turns=s->clamp=s->used=s->bed=s->done=s->cross=0;s->good=s->locked=s->rub=s->thread=1;s->mark++;return true;
}
bool there(const World* w,int i,int part){const Car* c=on_bench(const_cast<World*>(w),i);return c && part>=0 && part<int(c->held.h.pieces.size()) && c->held.h.pieces[part].there;}
bool take(World* w,int i,int part){
 if(!there(w,i,part))return false;
 for(const auto& s:w->cars[i].held.h.screws)if(s.part!=s.host && (s.part==part || s.host==part) && s.holds())return false;
 return car_part_take(w,i,part)==0;
}
bool put(World* w,int i,int part){const double none[3]={0,0,0};return !there(w,i,part) && car_part_place(w,i,part,none,none)==0;}
}

extern "C" {
int car_screw_torque(World* w,int i,int k,double moment,double most,double out[6]){
 Screw* s=bench::mine(w,i,k);if(!s || !std::isfinite(moment) || !(most>=0) || !out)return -1;
 const double lift=lifted(w->cars[i].held.h,*s);const int was=s->mark;const auto o=bench::turn(w,i,k,moment,most/(2*pi),lift);
 put(out,{o.turns*2*pi,phys::resists(*s,1,lift),phys::resists(*s,-1,lift),s->clamp,s->turns,s->good});return s->mark!=was;
}
int car_screw_set(World* w,int i,int k,double turns,double good,double used,double leans,double out[3]){
 Car* c=on_bench(w,i);if(!c || k<0 || k>=int(c->held.h.screws.size()) || !(turns>=0) || !(good>=0 && good<=1) || !(used>=0 && used<=1) || !(leans>=0))return -1;
 auto& a=c->held;Screw& s=a.h.screws[k];put(out,{0,0,0});
 if(turns>0){
  if(!a.h.pieces[s.part].there || !a.h.pieces[s.host].there)return -1;
  // The shank has to go through the hole of the part and into the thread behind it.
  const auto turn_of=[&](int p)->M{const auto& r=a.h.pieces[a.h.pieces[p].root];return r.node<0?M{}:r.R;};
  const V x=turn_of(s.part)*s.axis,y=turn_of(s.host)*s.axis,d=a.h.apart(s);const double off=norm(d-y*dot(d,y)),lean=std::acos(std::clamp(dot(x,y),-1.,1.));const double up=dot(d,y);put(out,{off,lean,up});
  if(turns*s.pitch>s.seat*s.pitch-up || off>s.hole+s.thread_room() || lean>2*(s.hole+s.thread_room())/s.length)return 1;}
 const double was=s.turns;if(was<=0)phys::bite(s,turns,leans);s.turns=turns;s.clamp=0;s.good=turns>0?good:s.good>0?-1:s.good;s.used=used;
 if(was<=0){s.bed=s.done=0;s.slid=s.bent=s.shift={};s.ease=1;}
 phys::turn(s,0);changed(*c);return 0;
}
int bench_grip(World* w,int i,int g,int part,const double force[3],const double moment[3],const double at[3]){
 Car* c=on_bench(w,i);if(!c || g<0 || g>=4 || part<-1 || part>=int(c->held.h.pieces.size()))return -1;
 auto& a=c->held;Grip next;next.part=part;
 if(part>=0){if(!finite3(force) || !finite3(moment) || !finite3(at) || !a.h.pieces[part].there || a.h.pieces[part].fixed)return -1;next.force=vec(force);next.moment=vec(moment);next.at=vec(at);}
 Grip& now=a.grips[g];if(now.part==next.part && norm(now.force-next.force)+norm(now.moment-next.moment)+norm(now.at-next.at)==0)return 0;
 if(now.part!=part){
  // The six unit pushes of this hand go over to the new part.
  for(auto& p:a.h.pushes)if(p.signal>=S_grip+6*g && p.signal<S_grip+6*g+6)p.piece=part;
  a.h.planned=false;}
 now=next;a.regrip=true;a.asleep=false;a.calm=0;return 0;
}
int car_bench(World* w,int i,double seconds,const double up[3],double floor){
 Car* c=on_bench(w,i);if(!c || !(seconds>=0) || !finite3(up) || !std::isfinite(floor) || norm(vec(up))<.1)return -1;
 auto& a=c->held;if(a.asleep || seconds==0)return 0;
 auto& h=a.h;const V top=unit(vec(up));
 for(auto& q:h.signals)q.mean=q.swing=q.hertz=0;
 h.signals[S_one].mean=1;
 for(int b=0;b<6;b++){auto& x=h.bases[b];x.a=top*9.81;x.alpha=x.w=x.hum={};x.mass=0;}
 for(auto& p:h.pieces)p.push=p.twist={};
 // The hands. Pushes turn with their part, hands do not.
 auto hands=[&]{for(int g=0;g<4;g++){const auto& q=a.grips[g];if(q.part<0 || !h.pieces[q.part].there)continue;const auto& r=h.pieces[h.pieces[q.part].root];const M back=r.node<0?M{}:transpose(r.R);
  const V f=back*q.force,m=back*q.moment+cross(q.at-h.pieces[q.part].centre,f);const double x[6]={f.x,f.y,f.z,m.x,m.y,m.z};for(int k=0;k<6;k++)h.signals[S_grip+6*g+k].mean=x[k];}};
 hands();
 if(!h.planned){h.plan();fasten(*c);a.regrip=false;}
 if(a.regrip){h.margins();a.regrip=false;}
 h.ground=[&](int,V at)->phys::Floor{return {at+top*(floor-dot(at,top)),top,{}};};
 const int steps=std::max(1,int(std::lround(seconds/.0005)));const double step=seconds/steps;
 for(int n=0;n<steps;n++){
  h.wake();if(!h.planned){h.plan();fasten(*c);}
  if(!h.loose_count){a.asleep=true;break;}
  hands();h.left.clear();h.move(step);
  // At rest: a second has gone by and nothing is a tenth of a millimetre from where it was.
  if(a.still.size()!=h.nodes.size())a.calm=0;
  if(a.calm<=0){a.still.clear();for(int p:h.nodes)a.still.push_back({h.pieces[p].x,h.pieces[p].q});}
  a.calm+=step;if(a.calm>=1.){bool far=false;for(int k=0;k<int(h.nodes.size());k++)far|=h.astray(k,a.still[k].first,a.still[k].second)>1e-4;a.calm=0;
   if(!far){      // what its screws hold sits tight again
    a.asleep=true;for(int p:h.nodes){auto& r=h.pieces[p];r.v=r.w={};r.quiet=1e9;}
    h.move(step);if(!h.planned){h.plan();fasten(*c);}for(int p:h.nodes)h.pieces[p].v=h.pieces[p].w={};break;}}}
 h.ground=nullptr;a.started=false;
 if(!h.planned){h.plan();fasten(*c);}
 return a.asleep?0:h.loose_count;
}
int car_part_place(World* w,int i,int part,const double moved[3],const double turned[3]){
 Car* c=on_bench(w,i);if(!c || part<0 || part>=int(c->held.h.pieces.size()) || !finite3(moved) || !finite3(turned))return -1;
 auto& a=c->held;auto& h=a.h;auto& p=h.pieces[part];if(p.there || (p.fixed && p.lies<0))return -1;
 if(p.fixed && norm(vec(moved))+norm(vec(turned))>1e-3)return -1;      // the engine moves it: on the bench it is in its place or away
 p.there=true;p.loose=!p.fixed;p.landed=false;p.c=p.centre;p.x=vec(moved);const V t=vec(turned);const double angle=norm(t),half=angle>1e-9?std::sin(.5*angle)/angle:.5;p.q={std::cos(.5*angle),t.x*half,t.y*half,t.z*half};p.R=basis(p.q);
 p.v=p.w=p.way=p.turned={};p.adrift=false;p.quiet=0;p.rested=h.lived;h.forget(part);
 for(auto& s:h.screws){if(s.part==part && s.host!=part)s.off=s.slid=s.bent=s.shift={};if(s.part==part || s.host==part)s.stood={};}
 changed(*c);h.plan();
 // A pin goes into the hole that it stands before.
 for(auto& q:h.ties)if(q.b==part || q.a==part){q.set=0;q.stood={};const V d=h.place(q.b,q.at)-h.place(q.a,q.at);const double z=dot(d,q.axis);if(q.kind==Tie::rope)q.gone=true;else if(q.kind==Tie::ring)q.gone=!h.pieces[q.a].there || !h.pieces[q.b].there || norm(d-q.axis*z)>q.room+.002 || std::abs(z)>q.reach+.002;else q.gone=false;}
 changed(*c);h.plan();fasten(*c);return 0;
}
int car_part_take(World* w,int i,int part){
 Car* c=on_bench(w,i);if(!c || part<0 || part>=int(c->held.h.pieces.size()))return -1;
 auto& a=c->held;auto& p=a.h.pieces[part];if(!p.there || (p.fixed && p.lies<0))return -1;
 for(auto& s:a.h.screws)if((s.part==part || s.host==part) && s.clamp>0 && s.part!=s.host)return 1;      // it is still screwed on
 for(auto& s:a.h.screws)if((s.part==part || s.host==part) && s.part!=s.host){if(s.turns>0 && s.good>0)s.good=-1;s.turns=s.clamp=0;}      // what was still in its thread falls out
 for(auto& t:a.h.ties)if(t.a==part || t.b==part)t.gone=true;
 for(int g=0;g<4;g++)if(a.grips[g].part==part)bench_grip(w,i,g,-1,nullptr,nullptr,nullptr);
 // A gasket that comes off, with this part or as this part, has borne nothing when a new one goes on.
 for(auto& s:a.h.screws)if(s.part==part || s.host==part)s.pressed=0;
 for(const auto& g:a.h.nip[part])a.h.screws[g.screw].pressed=0;
 p.there=p.loose=false;changed(*c);a.h.plan();fasten(*c);return 0;
}
int car_part_hook(World* w,int i,int part,int on){
 Car* c=on_bench(w,i);if(!c || part<0 || part>=int(c->held.h.pieces.size()) || !c->held.h.pieces[part].there)return -1;
 auto& h=c->held.h;int many=0;
 for(auto& t:h.ties)if(t.kind==Tie::rope && (t.a==part || t.b==part) && h.pieces[t.a].there && h.pieces[t.b].there && t.gone==(on!=0)){
  if(on && norm(h.apart(t))>t.reach+t.set)continue;      // it does not reach
  t.gone=!on;many++;}
 if(many)changed(*c);
 return many;
}
int car_part_way(World* w,int i,int part,const double way[3],double most,double out[2]){
 Car* c=on_bench(w,i);if(!c || part<0 || part>=int(c->held.h.pieces.size()) || !finite3(way) || norm(vec(way))<1e-9 || !(most>=0) || !out)return -1;
 auto& h=c->held.h;if(!h.pieces[part].there || h.pieces[part].fixed)return -1;
 if(!h.planned)h.plan();
 int hit=-2;double far=most;h.passage(part,unit(vec(way)),far,hit);double many=0;
 for(const auto& s:h.screws)many+=s.part==part && s.host!=part && s.holds() && h.pieces[s.host].there;
 for(const auto& t:h.ties)many+=(t.b==part || t.a==part) && !t.gone && t.kind==Tie::ring;
 put(out,{far,many});return hit;
}
}
