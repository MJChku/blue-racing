// The wind tunnel. The car stands on a moving belt and struts keep it in its place, so it meets the same Car::aero, the same springs
// and the same joints as on the road. Nothing here knows a force: this file only holds the car and reads what the engine works out.
#include "internal.hpp"
struct Tunnel {
#define X(name,count) double name[count];
#include "tunnel.def"
#undef X
};
#define X(name,count) +count
static_assert(sizeof(Tunnel)==sizeof(double)*(0
#include "tunnel.def"
));
#undef X
static void read(const Car& c,Tunnel& o,double share){
 const auto& s=c.setup->s;const double span=s.wheel_pos[2]-s.wheel_pos[8];
 auto add=[&](double* to,V v){to[0]+=v.x*share;to[1]+=v.y*share;to[2]+=v.z*share;};
 add(o.force,c.aero_force);add(o.moment,c.aero_moment);add(o.mass_centre,c.cg);
 for(int j=0;j<int(clip(s.aero_n[0],0,16));j++)if(alive(c,J_aero+c.setup->panel_joint[j])){
  const double down=-c.surface_force[j].y,front=span>0?(c.surface_lever[j]-s.wheel_pos[8]*down)/span:.5*down;
  add(o.panel_force+3*j,c.surface_force[j]);o.panel_on[j]+=share;
  o.panel_front[j]+=share*front;o.axle_downforce[0]+=share*front;o.axle_downforce[1]+=share*(down-front);
 }
 for(int k=0;k<2;k++)o.ride_height[k]+=share*c.body.point(V{0,s.hull[1],s.wheel_pos[6*k+2]}-c.cg).y;
 o.pitch[0]-=share*std::asin(clip(c.body.R.z.y,-1.,1.));o.roll[0]+=share*std::asin(clip(c.body.R.x.y,-1.,1.));
}
// On its own wheels. The struts push at the height of the road, where the tyres would, so the drag tips the car as it does on a straight.
static void strut(Car& c,double speed,double h,V& force,V& moment){
 auto& b=c.body;const V arm{0,-b.p.y,0};
 const V push=V{-b.v.x-.5*b.p.x,0,speed-b.v.z}*b.mass;b.at(push,arm);
 const double heading=std::atan2(b.R.z.x,b.R.z.z),turn=-(b.w.y+2*heading)/std::max(1e-12,b.inv_world.y.y);
 b.impulse({},{0,turn,0});force+=push/h;moment+=V{0,turn/h,0};
}
// On blocks: the body is kept at two heights above the belt, and the wheels do not matter.
static void block(Car& c,double speed,const double* height){
 const auto& s=c.setup->s;const double front=s.wheel_pos[2],rear=s.wheel_pos[8];
 const double pitch=std::asin(clip((height[1]-height[0])/std::max(.1,front-rear),-.5,.5));
 auto& b=c.body;b.q=rotation({1,0,0},pitch);b.L={};b.sync();b.v={0,0,speed};
 b.p.x=0;b.p.y=0;b.p.y=height[0]-b.point(V{0,s.hull[1],front}-c.cg).y;c.road.p={0,0,b.p.z};
}
extern "C" {
int car_tunnel(World* w,int i,const double* in,double dt,double* out){
 if(!w || !in || !out || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active || !w->track->stations.empty() || !(dt>0))return -1;
 for(int k=0;k<6;k++)if(!std::isfinite(in[k]))return -1;
 Tunnel o{};Car& c=w->cars[i];const double h=w->clock.step;const int steps=std::max(1,int(std::lround(dt/h)));V force{},moment{};
 const V wind{-in[2],0,0};if(c.wind.x!=wind.x){c.wind=wind;c.aero_age=0;}
 const bool blocks=in[3]>.5;for(auto& t:c.c)t.stop_load=0;
 for(int n=0;n<steps;n++){
  const double speed=in[0]+(in[1]-in[0])*(n+1)/steps;
  if(blocks){block(c,speed,in+4);c.aero(h);const V left=c.body.v;block(c,speed,in+4);c.holding(h,true);force+=(c.body.v-left)*(c.body.mass/h);}
  else{w->step(h);strut(c,speed,h,force,moment);o.floor_touch[0]+=(c.floor_mask!=0)/double(steps);
   for(int k=0;k<4;k++)o.wheel_load[k]+=c.c[k].load/steps;}
  read(c,o,1./steps);
 }
 if(!blocks){State s{};c.state(s,0);for(int k=0;k<4;k++){o.wheel_travel[k]=s.travel[k];o.stop_load[k]=s.stop_load[k];}}
 put(o.strut_force,force/steps);put(o.strut_moment,moment/steps);
 std::memcpy(out,&o,sizeof o);return sizeof o/sizeof(double);
}
// Air on every piece as it is now: kind, surface, force xyz on the piece in body axes, moment xyz about its centre, pressure coefficient outside, share open.
int car_air(World* w,int i,double* out,int most){
 if(!w || !out || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active)return -1;
 Car& c=w->cars[i];const auto& all=c.setup->pieces;double outside[80]{},before[80];std::copy_n(c.piece_outside,80,before);
 c.meet_air();const Channel kept=c.channel;c.under(outside);c.channel=kept;int n=0;
 for(int k=0;k<int(all.size());k++)if(all[k].kind==Piece::ground)c.piece_outside[k]=outside[k];
 for(const auto& p:all){if(n>=most)break;
  const V u=c.air_at(p.panel.at-c.cg,{});const double q=std::max(1e-9,.5*c.sky.density*dot(u,u));AirLoad f;double open=p.open;const bool off=c.gone(p);if(off)open=1;
  if(p.kind==Piece::ground)f=skin_panel(p.panel,u,c.sky.density,c.inner_air,outside[n]);
  else if(p.kind==Piece::duct){const double cp=!c.setup->skin?BASE_PRESSURE:skin_pressure(c.setup->skin->hull.slender,p.panel.out,u/std::sqrt(dot(u,u)+1e-12),p.stream*u/std::sqrt(dot(u,u)+1e-12));f.force=passage(p.panel.area()*p.share,p.extra,p.panel.out,u,c.sky.density,.8*q,q*cp);f.outside=cp*q;}
  else if(!off){const auto at=c.stance(p);double wide=0;f=c.piece_air(n,at,&wide);open=wide+(1-wide)*p.open;}
  double* r=out+10*n++;r[0]=p.kind;r[1]=p.holder;put(r+2,f.force);put(r+5,f.moment);r[8]=f.outside/q;r[9]=open;}
 std::copy_n(before,80,c.piece_outside);return n;
}
}
