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
}
void Car::steer(double h){
 const auto& s=setup->s;auto& p=hands;const double want=clip(p.push,-1,1);double& e=p.effort;
 if(std::abs(want)<1){if(want!=0)p.all=false;e=want+(e-want)*std::exp(-h/(p.all?arms::fade:arms::muscle));}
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
 for(int k=0;k<3;k++)if(!std::isfinite(in[k]))return -1;
 if(!p.on){
  p=Hands{};p.on=true;p.pedal[0]=c.gas;p.pedal[1]=c.brake;      // the wheel is where the last driver left it
  if(s.steer_ratio[0]>0 && std::abs(s.rack_per_rad[0])>1e-9)p.angle=(c.rack-s.rack_offset[0])/s.rack_per_rad[0]*s.steer_ratio[0];
 }
 if(!(s.steer_ratio[0]>0) || !(s.rack_rate[0]>0)){p.on=false;return -1;}
 p.push=in[0];p.foot[0]=in[1];p.foot[1]=in[2];return 0;
}
