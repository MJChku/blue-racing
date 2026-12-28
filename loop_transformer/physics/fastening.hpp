#pragma once
#include <algorithm>
#include <cmath>
#include "motion.hpp"
// One screw: what clamps it, what turns it back, and what breaks it. SI units; angles of the screw in turns.
//
// Why a screw comes loose. The lead of its thread always wants to turn it back with F p / 2 pi. Friction under the head and in the thread holds it. While
// the clamped faces slide sideways at the speed v, that friction points against v; only the small part of it that a rotation w tilts sideways still
// resists turning: over a ring of radius r the mean moment is mu F r^2 w / (2 v). Balance gives the angle turned back for each metre slid. No constant is
// fitted. The slide has to happen under the head and in the thread at once, and in the thread there is only the clearance between two reversals.
namespace phys {
struct Screw {
 int part=-1,host=-1,joint=-1,row=0;                                 // which bodies it clamps; which functional joint and row of equal screws it belongs to
 V at{},axis{0,1,0};                                                 // under the head, in the frame both bodies were built in; outward, from the host to the head
 double d=.008,pitch=.00125,area=3.66e-5,modulus=205e9,length=.03;   // m, m, m2, Pa, m
 double rate=4e7,yield=2.3e4,ultimate=2.9e4,endurance=5e7,room=2;    // N of clamp per m of thread, N, N, Pa of amplitude, turns of flow before it breaks
 double seat=10,mu=.12,hole=.0002,lock=0,flatten=8e-6,creep=0;       // turns to the seat; friction of thread and head; m of room round the shank; N m that a lock resists with; m that new faces lose; m/s of hot creep
 double keeps=1e9;                                                   // turns back after which its lock is down to 1/e
 double gives=0,fades=.12;                                           // on a gasket: share of a gain in clamp that the screws beside it lose, and m over which that fades
 double ring=0;                                                      // m, radius of gyration of the pressed ring between the faces, where the shape of the parts gives it
 double stick=.15;                                                   // friction of the clamped faces, dry steel and alloy
 // Under a plain bolt the pressure spreads in a cone from the head, 1.5 d wide, by half the length (VDI 2230-1), as far as usual edges go; a disc has R / sqrt 2.
 double face()const{return ring>0?ring:.3536*std::min(1.5*d+.5*length,3.5*d);}
 double edge()const{return 1.414*face();}                              // the outer edge of a disc with that radius of gyration of its load
 // State.
 double turns=0,clamp=0,good=1,used=0,bed=0,done=0;                  // good: 1 sound, 0 broken, below 0 gone; used: share of its fatigue life; bed: m that the faces have flattened, done: share of it
 double locked=1,rub=1;                                              // share of the lock that is left; friction of thread and head over that of a screw as delivered
 double cross=0,thread=1;                                            // rad that it leans because its thread caught the wrong flank; share of the thread that is whole
 double pressed=0;                                                   // N, the most that the gasket under it has borne
 int mark=0;                                                         // counts its changes
 V stood{};                                                         // how far the two sides stood apart when one of them last came to rest and was counted as in its place again, m
 V slid{},bent{},shift{},off{};                                      // where the faces, the head and the thread rest now, sideways, m; off: how far the part has moved since it was built
 double ease=1;                                                      // its faces have crept until it bears only this much of the side load that its stiffness asks for
 double slip=0;                                                      // m slid under the head since the last look
 double peak=0,sway=0;                                               // N in the shank and across the faces at the height of the blow that is on
 V from{},far{};                                                      // stress in the shank, Pa: along it and sqrt 3 times across it. Where its last swing began, and the farthest from there since
 double phi=.2;                                                      // share of a pull that the shank feels while the faces still press, see pull_share()
 bool holds()const{return turns>0 && good>0;}
 // What the shank bears while the parts are pulled apart with `pull`, or pressed together (below 0): a share of it as long as the faces touch, all of it once they part.
 double shank(double pull)const{return clamp>(1-phi)*pull?clamp+phi*pull:pull;}
 // One swing of the stress ends when it comes back from its farthest point by more than a tenth of what the thread stands for good; smaller ones cost nothing.
 // Half a cycle of that range is taken from its life.
 void swing(V now);
 double seated()const{return seat+bed/pitch;}
 double head()const{return .65*d;}                                   // mean radius of the pressed ring under the head
 double flank()const{return .5*(d-.649519*pitch);}
 // Half the clearance between both threads, radially: ISO 965-1, middle of the tolerance field 6g/6H.
 double thread_room()const{const double p=pitch*1e3;return .5e-6*(15+11*p+1.16*90*std::pow(p,.4)*std::pow(d*1e3,.1));}
 double bending()const{const double r=.5*(d-.938194*pitch),I=.25*pi*r*r*r*r,L=length+.8*d;return 12*modulus*I/(L*L*L);}      // shank between two parallel faces
 // Threads in engagement bear in proportion to their length; .6 of the full length are as strong as the shank (nut heights of ISO 898-2 leave such a reserve).
 double engaged()const{return std::clamp(turns/(.6*seat),0.,1.);}
 double strength()const{return ultimate*engaged()*thread;}
 double holds_back()const{return lock*locked;}                         // N m
 double friction()const{return mu*rub;}
 // A screw that leans by more than half a pitch over its width, less the clearance between the flanks, catches the next flight on one side.
 double straight()const{return std::max(0.,.5*pitch-1.1547*thread_room())/d;}
 // Then it cuts its way: half of the flights in engagement bear on the wrong flank as hard as they can. N.
 double cutting()const{return cross>0?.5*ultimate*thread*engaged():0;}
};
// VDI 2230-1: the shank and what it clamps are two springs side by side. The shank gives by its length between the threads, .5 d in the head and .8 d in the thread;
// the parts by the cone of pressure under the head (1.5 d wide), which opens with a slope of about a half as far as a tapped hole. `under`: modulus of the parts, Pa.
inline double pull_share(const Screw& s,double under){
 constexpr double slope=.5;const double d=s.d,wide=1.5*d,grip=std::max(.5*d,s.length-s.seat*s.pitch),cone=grip*2*slope;
 const double parts=std::log((wide+d)*(wide+cone-d)/((wide-d)*(wide+cone+d)))/(under*pi*d*slope),shank=(grip+1.3*d)/(s.modulus*s.area);
 return parts/(parts+shank);
}
// Load that the shank bears after a plastic stretch q, from 0 to 1 when it breaks: it hardens, then it necks.
inline double shank_flow(const Screw& s,double q){return s.yield+(s.ultimate-s.yield)*4*q*(1-q);}
enum class Stop {turned,reached,out,stripped,broke};      // why a screw went no further: all the turns asked for, the moment, out of its thread, thread gone, shank gone
// Turn a screw. Its thread draws the faces together; past the yield load the shank flows, and it breaks or strips.
inline Stop turn(Screw& s,double turns){
 const double per=s.rate*s.pitch;s.turns+=turns;s.mark++;
 if(turns>0){s.ease=1;if(s.cross>0)s.thread=std::min(s.thread,1-.5*s.engaged());}
 else if(turns<0 && s.lock>0)s.locked*=std::exp(turns/s.keeps);
 if(s.turns<=0){s.turns=s.clamp=s.cross=0;return Stop::out;}
 double q=1-s.good;
 const double stretch=s.turns-s.seated();
 double clamp=std::max(0.,per*(stretch-q*s.room));
 if(clamp>s.strength() && clamp>0 && s.engaged()*s.thread<1){s.turns=s.clamp=0;s.good=0;return Stop::stripped;}      // what is left of the threads strips
 if(clamp>shank_flow(s,q)){
  if(per*(stretch-s.room)>=shank_flow(s,1)){s.turns=s.clamp=0;s.good=0;return Stop::broke;}
  double a=q,b=1;for(int i=0;i<40;i++){const double m=.5*(a+b);(per*(stretch-m*s.room)>shank_flow(s,m)?a:b)=m;}
  q=b;clamp=shank_flow(s,q);
 }
 s.clamp=clamp;s.good=1-q;if(s.gives>0)s.pressed=std::max(s.pressed,clamp);
 return Stop::turned;
}
inline double turns_at(const Screw& s,double clamp){return s.seated()+(1-s.good)*s.room+clamp/(s.rate*s.pitch);}
// N m for each N in the thread: friction under the head and on the flanks.
inline double rubs(const Screw& s){return s.friction()*(s.head()+s.flank()/std::cos(pi/6));}
inline double cuts(const Screw& s){return s.cutting()*s.friction()*s.flank()/std::cos(pi/6);}
// Moment that it takes to turn the screw on (way 1) or back (-1): friction under the head and in the thread, with or against its lead. A lock holds it
// from turning back.
// `lift`: m that the part still stands off its place; then the screw only pulls at it.
inline double tension(const Screw& s,double lift){return lift>0?std::max(0.,s.rate*(s.pitch*(s.turns-s.seated()-(1-s.good)*s.room)+lift)):s.clamp;}
inline double resists(const Screw& s,int way,double lift=0){
 if(!s.holds())return 0;
 return std::max(0.,tension(s,lift)*(rubs(s)+way*s.pitch/(2*pi)))+cuts(s)*(way<0?.6:1.)+(way<0?s.holds_back():0);      // the way back runs in the groove that is already cut (estimate)
}
// Pull at a wrench with this moment, on (above 0) or back, over at most `most` turns. The screw goes as far as the moment beats what resists.
struct Pull {double turns=0;Stop why=Stop::turned;bool met=false,flowed=false;};      // met: the faces came together on the way; flowed: the shank stretched for good
inline Pull pull(Screw& s,double moment,double most,double lift=0){
 Pull o;if(!s.holds()){o.why=s.good>0?Stop::out:Stop::broke;return o;}
 if(moment==0 || most<=0)return o;
 const double from=s.turns,good=s.good,clamp=s.clamp;
 if(moment<0){if(-moment<=resists(s,-1,lift))o.why=Stop::reached;else o.why=turn(s,-std::min(most,s.turns));o.turns=s.turns-from;return o;}
 const double each=rubs(s)+s.pitch/(2*pi);
 if(lift>0){      // it draws the part in, which has to follow first
  const double go=std::clamp(turns_at(s,std::max(0.,moment-cuts(s))/each)-lift/s.pitch-s.turns,0.,most);o.why=turn(s,go);if(o.why==Stop::turned && go<most)o.why=Stop::reached;}
 else while(true){
  const double left=from+most-s.turns;if(left<=1e-12)break;
  if(resists(s,1)>=moment*(1-1e-9)){o.why=Stop::reached;break;}
  // As far as it only stretches in one go; past its yield load, or while it cuts, a hundredth of a turn at a time.
  const double want=std::max(0.,moment-cuts(s))/each,elastic=std::max(1e-7,s.seated()+(1-s.good)*s.room+want/(s.rate*s.pitch)-s.turns);
  const bool simple=want<=shank_flow(s,1-s.good) && s.good>=1 && s.cross<=0;o.why=turn(s,std::min(left,simple?elastic:std::min(elastic,.01)));if(o.why!=Stop::turned)break;}
 o.turns=o.why==Stop::stripped || o.why==Stop::broke?0:s.turns-from;o.met=clamp<=0 && s.clamp>0;o.flowed=s.good<good;return o;
}
inline double wrench(Screw& s,double moment,double most,double lift=0){return pull(s,moment,most,lift).turns;}
// The first flight bites, with the screw leaning by `lean` against the hole. How far it is in then decides nothing else.
inline void bite(Screw& s,double turns,double lean){s.turns=turns;s.clamp=0;s.cross=lean>s.straight()?lean:0;s.mark++;}
// One screw on a gasket has gained clamp beyond what the gasket has borne there (`before`): it gives, and the screws beside it lose some of theirs (elastic
// interaction; Bickford: 10 to 40 % goes in one round). Up to that load it is as stiff as steel, so a second round no longer moves the others.
inline double gasket_takes(const Screw& s,const Screw& other,double before){
 const double more=s.clamp-before;      // rounding is no gain
 return more>1e-9*s.clamp && other.clamp>0?std::min(other.clamp,s.gives*more*std::exp(-norm(other.at-s.at)/s.fades)):0.;
}
inline void flattened(Screw& s,double lost){s.bed+=lost/s.rate;turn(s,0);}
// Turns that a slide of `slip` metres under the head and in the thread turns the screw back while it pulls with `force`.
inline double turned_back(const Screw& s,double slip,double force){
 const double drive=force*s.pitch/(2*pi)-s.holds_back();if(slip<=0 || drive<=0)return 0;
 const double rh=s.head(),rt=s.flank(),hold=.5*force*s.friction()*(rh*rh+rt*rt/std::cos(pi/6));
 return slip*drive/hold/(2*pi);
}
// Move the clamped part sideways to `t` (m from where it was fitted) while the shank pulls with `force`. The shank bends until the head slides after it.
// The screw turns back with that. Returns the side force of the shank on the part.
inline V follow(Screw& s,V t,double force){
 const double k=s.bending();V bow=t-s.bent;double size=norm(bow);const double most=s.friction()*force/k;
 if(size>most){
  const V way=bow/size;const double slide=size-most;s.bent+=way*slide;bow=way*most;s.slip+=slide;
  const V before=s.shift;s.shift+=way*slide;const double c=s.thread_room(),r=norm(s.shift);if(r>c)s.shift=s.shift*(c/r);
  const double back=turned_back(s,std::min(slide,norm(s.shift-before)),force);
  if(back>0)turn(s,-std::min(back,s.turns));
 }
 return -bow*k;
}
// Share of a stroke of the clamped part, `stroke` m from end to end, in which both the head and the thread slide.
inline double sliding_share(const Screw& s,double stroke,double force){
 if(stroke<=0)return 1;
 return std::clamp(std::min(stroke-2*s.friction()*force/s.bending(),2*s.thread_room())/stroke,0.,1.);
}
// Faces that still stick give a little, and the shank bends with them. From about half of its friction on, parts of head and thread slide (localised slip, Pai
// and Hess 2002; that it starts at half and grows with the square is an estimate). `sway` is how far the faces go to and fro about a middle that lies
// `aside`, m; the shank pulls with `force`. Metres that the head slides in each swing.
inline double creeping_slip(const Screw& s,double sway,double aside,double force){
 const double free=s.friction()*force/s.bending(),far=sway+aside;if(sway<=0 || far<=.5*free)return 0;
 const double x=free>0?2*std::min(1.,far/free)-1:1.;return 4*sway*x*x;
}
// Rough faces under a clamp flatten each other's peaks, most of it in the first `cycles` load changes: the share that is done, 1 in the end.
inline double bedding(double done,double load_changes,double cycles){return 1-(1-done)*std::exp(-load_changes/cycles);}
// Share of the fatigue life that `cycles` load swings of this amplitude use. Above the endurance limit it falls with the third power, below it with the fifth
// (Haibach), because smaller swings still drive a crack that larger ones have started. The limit holds for 2 million cycles (VDI 2230-1).
inline double life_used(double amplitude,double limit,double cycles){const double x=amplitude/limit,x2=x*x;return cycles/2e6*x2*x*(x>1?1.:x2);}
inline void Screw::swing(V now){
 if(from.x==0 && far.x==0 && from.y==0 && far.y==0){from=far=now;return;}      // tightening is no swing
 if(norm(now-from)>=norm(far-from)){far=now;return;}
 if(norm(now-far)>.1*endurance){used+=life_used(.5*norm(far-from),endurance,.5);from=far;far=now;}
}
// Mean frequency of a random vibration from the mean squares of a signal and of its rate (Rice).
inline double crossing_rate(double square,double rate_square){return square>0?std::sqrt(rate_square/square)/(2*pi):0;}
// Load on the worst screw of a group, over the equal share, when the load acts at a place beside its middle: the elastic method for eccentric groups
// (Shigley, Mechanical Engineering Design, 8-12). `grip`: friction radius of a head, all that a single screw has against a moment, m.
inline double worst_share(const V* at,int n,V load,double grip){
 V middle{};for(int i=0;i<n;i++)middle+=at[i]*(1./n);
 double square=0,far=0;for(int i=0;i<n;i++){const V r=at[i]-middle;const double d=dot(r,r)+grip*grip;square+=d;far=std::max(far,d);}
 return 1+n*norm(load-middle)*std::sqrt(far)/square;
}
} // namespace phys
