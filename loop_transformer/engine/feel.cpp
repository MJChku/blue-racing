// What reaches a person in the car: the pull and the shaking of the steering wheel, the shaking of the seat, and the blows of whatever has play.
// It only listens. Nothing here acts on the car.
#include "internal.hpp"
struct FeelOut {
#define X(name,count) double name[count];
#include "feel.def"
#undef X
};
void Car::sense(double h){
 const V seat=vec(setup->s.driver_pos)+V{0,-.206,-.057}-cg;      // the driver's hips, m: they lie that far below and behind the mass centre of a person who sits like this (tools/body/positions.json)
 auto& f=feel;const V v=body.velocity(body.R*seat);
 if(f.seen){
  const V a=transpose(body.R)*((v-f.last)*(1/h));f.seat[0].add(a.x,4,80,h);f.seat[1].add(a.y,4,80,h);f.seat[2].add(a.z,4,80,h);
  if(hands.on)f.rim.add(hands.pull,4,60,h);
  f.time+=h;
 }
 f.last=v;f.seen=true;
}
// A part of `mass` kg that slides `slide` m/s in all between two stops `room` m apart. It gathers speed on the way, so it arrives with twice the
// mean, and loses three quarters of its energy in the blow (a restitution of .5 for steel with oil or paint between, estimate).
static void blows(double mass,double slide,double room,double out[2]){
 const double hits=room>0?slide/room:0;out[0]=.75*.5*mass*4*slide*slide*std::min(hits,400.);out[1]=hits;}
double Car::hung_mass(int j)const{
 const auto& s=setup->s;
 if(j<J_wheel)return c[(j<J_link_out?j-J_link_in:j<J_coil_top?j-J_link_out:0)/5].b.mass*.5;
 if(j<J_arb_mount)return j<J_hub?s.wheel_mass[j-J_wheel]:j<J_caliper?s.wheel_mass[j-J_hub]:s.disc_mass[(j-J_caliper)%4];
 if(j>=J_engine_mount && j<J_engine_mount+4)return motor.mass/4;
 if(j>=J_aero && j<J_aero+16)for(int k=0;k<int(clip(s.aero_n[0],0,16));k++)if(setup->panel_joint[k]==j-J_aero)return s.aero_mass[k];
 return 2;                                                        // kg, of a small part (estimate)
}
extern "C" int car_feel(World* w,int i,double* out){
 if(!w||!out||i<0||std::size_t(i)>=w->cars.size()||!w->cars[i].active)return -1;
 auto& c=w->cars[i];auto& f=c.feel;auto& p=c.hands;FeelOut o{};
 o.wheel_angle[0]=p.angle;o.wheel_speed[0]=p.speed;o.wheel_pull[0]=p.pull;o.effort[0]=p.effort;o.pedal[0]=p.pedal[0];o.pedal[1]=p.pedal[1];
 o.rim[0]=f.rim.level(f.time);o.rim_rate[0]=f.rim.rate();
 for(int k=0;k<3;k++){o.seat[k]=f.seat[k].level(f.time);o.seat_rate[k]=f.seat[k].rate();}
 for(int j=0;j<nj;j++){const auto& a=c.joints[j];const double went=a.slip<f.slip[j]?a.slip:a.slip-f.slip[j];f.slip[j]=a.slip;
  if(f.time>0 && went>0 && a.play>0 && !a.broken){double q[2];blows(c.hung_mass(j),went/f.time,2*a.play,q);o.knock[j]=q[0];o.knock_rate[j]=q[1];}}
 for(auto* x:{&f.seat[0],&f.seat[1],&f.seat[2],&f.rim})x->square=x->change=0;
 f.time=0;f.on=true;std::memcpy(out,&o,sizeof o);return 0;
}
extern "C" int engine_blows(double mass,double slide,double room,double out[2]){
 if(!out||!(mass>=0)||!(slide>=0)||!(room>0))return -1;
 blows(mass,slide,room,out);return 0;
}
