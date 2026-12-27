#pragma once
#include <vector>
#include "elements.hpp"
namespace phys {
struct Distance {int a,b;V local_a,local_b;double length,k,c;Joint joint{};};
struct Gear {int a,b;double ratio,limit;};
struct Plane {V n;double height,restitution,mu;};
struct Sphere {int body;double radius,restitution=.3,mu=.4;};
struct FlowSurface {int body;V at,normal;double area,drag,lift;};
struct System {
 Clock clock{};Medium medium{};Ledger exchange{};V gravity{0,-9.81,0};
 std::vector<Body> bodies;
 std::vector<Distance> links;
 std::vector<Rotor> rotors;
 std::vector<Gear> gears;
 std::vector<Plane> planes;
 std::vector<Sphere> spheres;
 std::vector<FlowSurface> surfaces;
 std::vector<Threaded> threaded;
 std::vector<Reservoir> volumes;
 std::vector<Port> ports;
 std::vector<LiquidLine> lines;
 std::vector<double> volume_flow;
 std::vector<HeatNode> nodes;
 std::vector<HeatLink> thermal_links;
 std::vector<double> powers,scratch;

 Ledger audit()const{
  Ledger l=exchange;
  for(const auto& b:bodies)if(b.im)l.observe(b,gravity);
  for(const auto& r:rotors)l.kinetic+=r.energy();
  for(const auto& d:links)if(!d.joint.broken){
   double x=deadband(norm(bodies[d.a].point(d.local_a)-bodies[d.b].point(d.local_b))-d.length-d.joint.offset,d.joint.play);
   l.potential+=.5*d.k*d.joint.factor*x*x;}
  for(const auto& t:threaded)l.potential+=t.clamp*t.clamp/(2*t.thread.rate);
  for(const auto& line:lines)l.potential+=line.energy;
  for(const auto& r:volumes)l.heat+=r.state.internal_energy;
  for(const auto& n:nodes)l.heat+=n.capacity*n.temperature;
  return l;
 }
 void step(double dt){clock.advance(dt,[&](double h){
  for(auto& b:bodies)if(b.im)b.v+=gravity*h;
  for(const auto& s:surfaces){
   auto& b=bodies[s.body];if(!b.im)continue;
   V arm=b.R*s.at,relative=b.velocity(arm)-medium.wind,dir=unit(relative);
   V n=b.R*s.normal;V across=unit(n-dir*dot(n,dir));
   auto f=fluid_forces(dynamic_pressure(medium.density,norm(relative)),s.area,s.drag,s.lift);
   V j=(across*f.lift-dir*f.drag)*h;b.at(j,arm);
   V mean=(relative+b.velocity(arm)-medium.wind)*.5;
   exchange.heat+=std::max(0.,-dot(j,mean));exchange.work+=dot(j,medium.wind);
   exchange.numerical-=std::max(0.,dot(j,mean));
  }
  for(auto& l:links){
   Body& a=bodies[l.a];Body& b=bodies[l.b];
   V ra=a.R*l.local_a,rb=b.R*l.local_b,delta=b.p+rb-a.p-ra;
   Row row[]={{unit(delta),ra,rb,norm(delta)-l.length,l.k,l.c,&l.joint}};
   connect(a,b,row,h,&exchange);}
  for(auto& t:threaded){
   Body& a=bodies[t.a];Body& b=bodies[t.b];V point=(a.p+b.p)*.5;
   V ra=point-a.p,rb=point-b.p;V rel=b.velocity(rb)-a.velocity(ra);
   V tangent=rel-t.normal*dot(t.normal,rel);double speed=norm(tangent);
   if(speed>0 && a.im+b.im>0){
    V dir=tangent/speed;double inv=mobility(a,ra,dir)+mobility(b,rb,dir);
    double j=std::min(t.clamp*t.thread.seat_mu*h,speed/inv);
    V impulse=tangent*(j/speed);a.at(impulse,ra);b.at(-impulse,rb);
    double after=speed-j*inv;exchange.heat+=j*(speed+after)*.5;
    double initial=t.clamp;t.clamp=t.thread.loosen(initial,after*h,1);
    exchange.heat+=(initial*initial-t.clamp*t.clamp)/(2*t.thread.rate);}
  }
  for(auto& p:ports)transfer(volumes[p.a],volumes[p.b],p.area,p.cd,h);
  for(std::size_t i=0;i<std::min(lines.size(),volume_flow.size());i++)exchange.work+=lines[i].inject(volume_flow[i]*h);
  if(!nodes.empty()){scratch.resize(nodes.size()*nodes.size());
   heat_network_step(nodes.data(),nodes.size(),thermal_links.data(),thermal_links.size(),
    powers.size()==nodes.size()?powers.data():nullptr,h,nodes.data(),scratch.data());}
  if(powers.size()==nodes.size())for(double power:powers)exchange.work+=power*h;
  for(auto& g:gears)couple(rotors[g.a],rotors[g.b],g.ratio,g.limit*h,exchange);
  for(auto& r:rotors)r.advance(h);
  for(auto& b:bodies)b.advance(h);
  for(std::size_t i=0;i<spheres.size();i++)for(std::size_t j=0;j<i;j++){
   auto a=spheres[i],b=spheres[j];if(a.body==b.body)continue;
   Body& A=bodies[a.body];Body& B=bodies[b.body];V d=A.p-B.p;
   double length=norm(d),depth=a.radius+b.radius-length;if(depth<0)continue;
   V n=length>1e-12?d/length:V{1,0,0};
   V contact=(A.p-n*a.radius+B.p+n*b.radius)*.5;
   impact(A,B,contact,n,std::min(a.restitution,b.restitution),std::sqrt(a.mu*b.mu),exchange);
   separate(A,B,n,depth);
  }
  for(auto s:spheres)for(auto p:planes){
   auto& b=bodies[s.body];V contact=b.p-p.n*s.radius;
   double depth=p.height-dot(contact,p.n);
   if(depth>=0){Body support;support.set_mass(0,{});impact(b,support,contact,p.n,p.restitution,p.mu,exchange);
    separate(b,support,p.n,depth);}
  }
 });}
};
}
