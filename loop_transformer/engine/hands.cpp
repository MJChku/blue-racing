// The steering wheel between two arms and the rack, and the feet. The wheel turns as far and as fast as the arms move it against what the front tyres
// put on the rack. Nothing here knows the road or a slide: the wheel is heavy at speed, goes light when the front slides, runs into a slide by itself
// when the arms let go, and pulls to one side with a dragging brake or a bent arm, because the forces on the rack do.
#include "internal.hpp"
namespace arms {
 constexpr double strength=20,quick=20;     // N m of two arms on the wheel, and rad/s at which they can no longer push (estimates)
 constexpr double passive=1,inertia=.10;    // N m per rad/s and kg m2 of arms that hold the wheel, with the wheel itself (estimates)
 constexpr double rub=.35;                  // N m of friction in the column and the rack, at the wheel (estimate)
 constexpr double muscle=.06;               // s in which a muscle takes up or drops a force that is asked for (measured: 40 to 80 ms)
 // Whoever asks for everything, as a key does, does not say how much they mean. The push then grows for as long as they ask, per second, and per
 // second for each unit there is already, and fades in this many seconds afterwards (estimates).
 constexpr double rise=1.2,summon=2,fade=.2;
 constexpr double down[2]{6,7},up=12;       // strokes per second of a foot on throttle and brake, and off them (estimates)
 // Hands that stay on the wheel hold it like a spring, N m per rad, with a damper, N m per rad/s (arms tensed a little, estimates). They turn it from `begin` up to `full` rad/s, which takes them `swift` rad/s2, go back to the middle at `home` rad/s, slowing down over the last `settle` s, and feel it within `sense` s when the front tyres slide.
 constexpr double stiff=30,damp=3,begin=2,full=5,swift=8,home=6,settle=.09,sense=.05;
 constexpr double follow=.03;               // s: evens out the steps in which the angle of a phone arrives, 40 a second
 // They see it coming: `ahead` s from how it grew over the last `trend` s. From `near` before the limit on they turn more slowly.
 constexpr double ahead=.3,trend=.15,near=.6;
 // A driver knows how strongly their own car answers, and turns no faster than the pull to the side may grow, m/s3 (an estimate, see NOTES.md).
 constexpr double grow=55;
 // Share of the footprint that slides when a person stops turning. The wheel is heaviest near a quarter; beyond the whole the tyre only gets worse.
 constexpr double enough=.55;
}
// Where hands that stay on the wheel want it. They turn on until the front tyres slide as much as was meant, and take the wheel back to the middle when
// nothing is asked. How far that is at which speed, load or water, nobody tells them: they feel it in the rim.
void Car::reach(double h){
 auto& p=hands;const double before=p.aim;
 if(p.firm>1){                                                     // a phone held like a wheel says where: the hands follow it as fast as arms can
  p.aim+=clip((p.push-p.aim)*(1-std::exp(-h/arms::follow)),-.5*arms::quick*h,.5*arms::quick*h);
  p.aim=clip(p.aim,p.angle-.8,p.angle+.8);p.along=(p.aim-before)/h;p.pace=0;return;
 }
 const double want=clip(p.push,-1,1);double slid=0,load=0;
 for(int i=0;i<2;i++){slid+=c[i].load*c[i].skating;load+=c[i].load;}
 p.skid+=((load>0?slid/load:0)-p.skid)*(1-std::exp(-h/arms::sense));p.slow+=(p.skid-p.slow)*(1-std::exp(-h/arms::trend));
 // Pull to the side per rad of the wheel is speed^2/(wheelbase*ratio) while the tyres roll: quick hands in a hairpin, calm ones at 200 km/h.
 const double speed=std::max(1.,norm(body.v)),most=arms::grow*std::max(.1,setup->c[0].hub.z-setup->c[2].hub.z)*std::max(1.,setup->s.steer_ratio[0])/(speed*speed);
 if(want==0 || p.aim*want<0){                                      // back to the middle first
  const double back=std::min({arms::home,std::abs(p.aim)/arms::settle,most})*h;p.pace=0;p.aim-=clip(p.aim,-back,back);if(want!=0 && std::abs(p.aim)<.05)p.aim=0;
 }else{
  p.pace=std::min(most,clip(p.pace+arms::swift*h,arms::begin,arms::full));
  const double left=std::abs(want)*arms::enough-(p.skid+arms::ahead/arms::trend*(p.skid-p.slow))*(want<0?-1:1);
  p.aim+=(want<0?-1:1)*p.pace*clip(left/arms::near,-.5,1.)*h;
  if(p.aim*want<0)p.aim=0;
 }
 p.aim=clip(p.aim,p.angle-.8,p.angle+.8);                          // no further than the arms are from the wheel
 p.along=(p.aim-before)/h;
}
void Car::steer(double h){
 const auto& s=setup->s;auto& p=hands;const double want=clip(p.push,-1,1);double& e=p.effort;
 if(p.firm>0){
  reach(h);const double ask=clip((arms::stiff*(p.aim-p.angle)+arms::damp*(p.along-p.speed)+arms::passive*p.along-(p.firm>1?p.pull:0))/arms::strength,-1.,1.);   // who holds an angle also holds against the pull that they feel
  p.all=false;e=ask+(e-ask)*std::exp(-h/arms::muscle);
 }else if(std::abs(want)<1){if(want!=0)p.all=false;e=want+(e-want)*std::exp(-h/(p.all?arms::fade:arms::muscle));}
 else{p.all=true;if(e*want<0)e*=std::exp(-h/arms::muscle);
  e+=want*h*(arms::rise+(e*want>0?arms::summon*std::abs(e):0));e=clip(e,-1,1);}
 for(int k=0;k<2;k++){const double goal=clip(p.foot[k],0,1);
  p.pedal[k]=goal>p.pedal[k]?std::min(goal,p.pedal[k]+arms::down[k]*h):std::max(goal,p.pedal[k]-arms::up*h);input[1+k]=p.pedal[k];}
 const bool joined=alive(*this,J_column)&&alive(*this,J_rack)&&std::abs(s.rack_per_rad[0])>1e-9;
 const double lead=joined?s.rack_per_rad[0]/s.steer_ratio[0]:0;      // m of the rack per rad of the wheel
 // The motor adds to what the column brings, until the rack moves as fast as it can turn.
 const double motor=joined?s.steer_assist[0]*std::max(0.,1-std::abs(p.speed*lead)/s.rack_rate[0]):0;
 p.pull=rack_force*lead/(1+motor);
 const double tired=clip(1-p.speed*(e<0?-1:1)/arms::quick,0,1.3),torque=e*arms::strength*tired+p.pull;
 double w=(p.speed+h/arms::inertia*torque)/(1+h/arms::inertia*arms::passive);const double stick=h/arms::inertia*arms::rub;
 w=std::abs(w)<=stick?0:w-std::copysign(stick,w);p.angle+=w*h;
 if(joined){
  const double at=s.rack_offset[0]+p.angle*lead,end=clip(at,-s.rack_max[0],s.rack_max[0]);
  if(end!=at){p.angle=(end-s.rack_offset[0])/lead;w=0;}
  rack=end;
 }
 p.speed=w;
}
extern "C" int car_hands(World* w,int i,const double* in){
 if(!w||i<0||std::size_t(i)>=w->cars.size()||!w->cars[i].active)return -1;
 auto& c=w->cars[i];auto& p=c.hands;const auto& s=c.setup->s;
 if(!in){p.on=false;return 0;}
 for(int k=0;k<4;k++)if(!std::isfinite(in[k]))return -1;
 if(!p.on){
  p=Hands{};p.on=true;p.pedal[0]=c.gas;p.pedal[1]=c.brake;      // the wheel is where the last driver left it
  if(s.steer_ratio[0]>0 && std::abs(s.rack_per_rad[0])>1e-9)p.angle=(c.rack-s.rack_offset[0])/s.rack_per_rad[0]*s.steer_ratio[0];
 }
 if(!(s.steer_ratio[0]>0) || !(s.rack_rate[0]>0)){p.on=false;return -1;}
 p.push=in[0];p.foot[0]=in[1];p.foot[1]=in[2];if(in[3]>0 && p.firm==0)p.aim=p.angle;p.firm=in[3]>1?2:in[3]>0;return 0;
}
