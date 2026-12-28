#pragma once
#include <algorithm>
#include <cmath>
#include <vector>
#include "motion.hpp"
// Air on panels, in SI units. A panel is a flat piece with a place, a direction out of it and a size. It lies in the skin of a closed shape, stands
// free with air on both faces, or anything between. Nothing here knows what a panel belongs to. Laws and sources: LAWS-panel.md.
namespace phys {
struct Panel {
 V at,out,ahead;                    // centre, direction out of the skin (or of the upper face), direction of the leading edge
 double span,chord,thick=0;         // m across and along `ahead`
 double camber=0;                   // rise over chord, positive when the load goes against `out`
 double rough=0;                    // 0 smooth, 1 crumpled: the share over which the flow no longer follows it
 double round=1;                    // load of its bluff side over that of a sharp plate
 double tips=0;                     // m, height of plates across both ends
 double flap=0;                     // m, height of a strip square to the trailing edge
 double area()const{return span*chord;}
};
struct AirLoad {V force{},moment{};double outside=0;};   // N, N m about the centre of the panel, Pa on its outer face against the still air
inline double ease(double x){x=std::clamp(x,0.,1.);return x*x*(3-2*x);}

// Potential flow about a closed shape near the ground, from its own panels: each is tiled with sources just strong enough that no air passes through
// it (Hess and Smith), and the ground mirrors them. Panels that face back are left open: a wake as thick as the shape leaves there.
// Tiles smaller than the steps between flat panels would follow those steps and not the shape, so they have a fixed size.
struct Shape {
 static constexpr double TILE=.40;  // m
 struct Tile {V at,out;double area,strength[3];int panel;};
 std::vector<Tile> tiles;
 double slender=0;                  // height over length, for the load of a stream from the side
 double nose=0;                     // suction of the rounded edges between flat panels, for those that meet the stream squarely (see fit_nose)
 static V source(V place,V at,double area){const V d=place-at;const double r2=std::max(dot(d,d),area/3.14159265358979);return d*(area/(4*3.14159265358979*r2*std::sqrt(r2)));}
 static V mirrored(V a){return {a.x,-a.y,a.z};}
 V pull(V place,const Tile& t)const{return source(place,t.at,t.area)+source(place,mirrored(t.at),t.area);}
 void build(const std::vector<Panel>& panels,double height,double length){
  slender=height/std::max(.1,length);tiles.clear();
  for(std::size_t k=0;k<panels.size();k++){const Panel& p=panels[k];if(p.out.z<-.7 || p.area()<=0)continue;
   const V ahead=unit(p.ahead-p.out*dot(p.ahead,p.out)),side=cross(p.out,ahead);const int n=std::clamp(int(std::lround(p.span/TILE)),1,12),m=std::clamp(int(std::lround(p.chord/TILE)),1,12);
   for(int i=0;i<n;i++)for(int j=0;j<m;j++)tiles.push_back({p.at+side*(p.span*((i+.5)/n-.5))+ahead*(p.chord*((j+.5)/m-.5)),p.out,p.area()/(n*m),{0,0,0},int(k)});}
  const int n=int(tiles.size());std::vector<double> A(n*(n+3));auto at=[&](int i,int j)->double&{return A[i*(n+3)+j];};
  for(int i=0;i<n;i++){const V o=tiles[i].out;
   for(int j=0;j<n;j++)at(i,j)=i==j?.5+dot(o,source(tiles[i].at,mirrored(tiles[i].at),tiles[i].area)):dot(o,pull(tiles[i].at,tiles[j]));
   at(i,n)=-o.x;at(i,n+1)=-o.y;at(i,n+2)=-o.z;}
  for(int c=0;c<n;c++){int best=c;for(int i=c+1;i<n;i++)if(std::abs(at(i,c))>std::abs(at(best,c)))best=i;
   if(std::abs(at(best,c))<1e-9){tiles.clear();return;}
   if(best!=c)for(int j=c;j<n+3;j++)std::swap(at(c,j),at(best,j));
   for(int i=c+1;i<n;i++){const double f=at(i,c)/at(c,c);if(f!=0)for(int j=c+1;j<n+3;j++)at(i,j)-=f*at(c,j);}}
  for(int k=0;k<3;k++)for(int i=n-1;i>=0;i--){double s=at(i,n+k);for(int j=i+1;j<n;j++)s-=at(i,j)*tiles[j].strength[k];tiles[i].strength[k]=s/at(i,i);}
 }
 // Velocity at a place for a stream of 1 m/s along each axis, as the columns of a matrix.
 M stream(V place)const{M m{};for(const auto& t:tiles){const V f=pull(place,t);m.x+=f*t.strength[0];m.y+=f*t.strength[1];m.z+=f*t.strength[2];}return m;}
 // The same on panel `k` itself, as the mean over its tiles; a panel without tiles has the stream at its centre.
 M on(int k,V place)const{
  M sum{{0,0,0},{0,0,0},{0,0,0}};double area=0;
  for(const auto& t:tiles)if(t.panel==k){
   M m{};for(const auto& s:tiles){const V f=&s==&t?t.out*.5+source(t.at,mirrored(t.at),t.area):pull(t.at,s);m.x+=f*s.strength[0];m.y+=f*s.strength[1];m.z+=f*s.strength[2];}
   sum.x+=m.x*t.area;sum.y+=m.y*t.area;sum.z+=m.z*t.area;area+=t.area;}
  return area>0?M{sum.x/area,sum.y/area,sum.z/area}:stream(place);}
};
// A loaded panel is a vortex along its span, a quarter chord behind its leading edge (Kutta and Joukowski). This is the velocity it gives
// a place, m/s per m2/s of its circulation (Biot and Savart); a wall at that place doubles what runs along it.
inline V vortex(const Panel& p,V place){
 const V side=cross(p.out,p.ahead),core=p.at+p.ahead*(.25*p.chord),a=place-(core-side*(.5*p.span)),b=place-(core+side*(.5*p.span)),c=cross(a,b);
 const double inside=std::max(dot(c,c),.01*p.chord*p.chord*p.span*p.span);
 return c*(p.span*dot(side,a/std::max(1e-6,norm(a))-b/std::max(1e-6,norm(b)))/(4*3.14159265358979*inside));
}
// Its circulation over the speed of the stream, m, from its load.
inline double circulation(const Panel& p,V force,V air,double density){
 const double v=dot(air,air);return v<1?0:dot(cross(force,air),cross(p.out,p.ahead))/(density*v*std::sqrt(v)*p.span);
}
constexpr double BASE_PRESSURE=-.20;         // pressure coefficient of a wake behind a blunt end
// Pressure coefficient on the skin where it faces `out`. `along`: direction of the undisturbed stream (unit vector), `local`: the velocity that the
// shape makes at this place for that stream. The air runs along the skin with the tangential part of it. On the lee it leaves the skin where that
// falls away by more than 20 degrees, and leaves the pressure of a wake.
// `whole` is false over a hole: its sharp rim has no suction.
inline double skin_pressure(const Shape& s,V out,V along,V local,bool whole=true){
 const double lee=dot(out,along);const V run=local-out*dot(local,out);double p=1-dot(run,run);
 if(lee>0){const double left=ease(lee/.35);p=std::min(p,BASE_PRESSURE*left+p*(1-left));}
 else if(whole){const double e=lee*lee;p-=s.nose*e*e*e;}
 // A stream from the side meets the whole shape as a low wing on its edge (Jones: half pi times height over length, per radian).
 const double side=out.x*along.x;p-=.5*3.14159265358979*s.slender*side*(side>0?1-ease(lee/.7):1);
 return std::clamp(p,-1.5,1.);
}
// The front half of a body in potential flow has no pressure drag. Flat facets cut off its rounded edges and their suction; this finds what they
// have to take up for it, for the stream along -z. `list` gives a facet and its local velocity.
template<class List> double fit_nose(const Shape& s,const List& list){
 double push=0,square=0;Shape plain=s;plain.nose=0;const V along{0,0,-1};
 for(const auto& [panel,local]:list)if(panel.out.z>0){const double z=panel.out.z,a=panel.area()*z;push+=skin_pressure(plain,panel.out,along,local)*a;square+=a*std::pow(z,6);}
 return square>0?std::max(0.,push/square):0;
}

// Both faces in the stream: a wing of any aspect ratio up to its stall, and a bluff plate beyond. `air` is the velocity of the air against the panel.
inline AirLoad free_panel(const Panel& p,V air,double density){
 constexpr double pi=3.14159265358979;AirLoad out;const double speed=norm(air),area=p.area();if(speed<1e-6 || area<=0)return out;
 const double q=.5*density*speed*speed,normal=dot(air,p.out);const V flat=air-p.out*normal;const double run=norm(flat);
 const V back=run>1e-9*speed?flat/run:-p.ahead;const double s=normal/speed,c=run/speed,face=-dot(back,p.ahead);
 const double width=p.span*std::abs(face)+p.chord*std::sqrt(std::max(0.,1-face*face)),depth=area/std::max(1e-9,width);
 const double aspect=width/depth*(1+1.9*p.tips/std::max(1e-9,p.span)*std::abs(face));
 // Curvature and a strip at the trailing edge turn the stream only when it comes from ahead. The strip counts as a flap with a third of its angle.
 const double bend=std::max(0.,face)*(2*p.camber+(p.flap>0?.35*4/pi*std::sqrt(p.flap/p.chord):0));
 const double lean=s-bend*c,slope=2*pi*aspect/(2+std::sqrt(4+aspect*aspect));
 const double attached=slope*lean*c,section=std::abs(attached)/(2*pi);
 // The flow leaves a thin plate from a section lift of about .75 on, a nose as round as that of a wing section of 8 % from 1.3 on; curvature adds to it.
 const double blunt=std::clamp(p.thick/p.chord/.08,0.,1.);
 const double apart=std::max({p.rough,ease((section-.4*bend-.12-.087*blunt)/.12),ease((std::abs(s)-.5)/.35)});
 const double bluff=(1.11+.018*std::min(aspect,50.))*p.round*s/(.56+.44*std::abs(s));
 const double load=(1-apart)*attached+apart*bluff;
 // Suction on a thick nose turns the force square to the stream; what stays is the drag of the lift itself. A sharp edge loses the suction.
 const double nose=blunt*(1-apart),induced=attached*attached/(pi*aspect*.9),tilt=std::abs(load*s);
 const double pull=tilt*c>0?nose*(tilt-induced):-nose*induced,skin=2*(.0045+.03*p.rough)*(1+2*p.thick/p.chord);
 out.force=(p.out*load+back*(skin*c*c-pull/std::max(.2,c)+(1-nose)*std::max(0.,induced-tilt)))*(q*area);
 out.moment=cross(back*(-depth*((1-apart)*.25+apart*.2*c*c)),p.out*(load*q*area));return out;
}
// A panel in the skin of a shape. `inner` is the pressure behind it, Pa against the still air; `outer` replaces the law of the skin where the flow
// outside is known better. The rest of the air rubs along it.
inline AirLoad skin_panel(const Panel& p,V air,double density,double inner,double outer){
 AirLoad out;const double speed=norm(air);out.outside=outer;const V flat=air-p.out*dot(air,p.out);
 out.force=p.out*((inner-outer)*p.area())+flat*(.5*density*speed*p.area()*(.0040+.02*p.rough));return out;
}
// A panel that has moved out of its place by `open` (0 shut, 1 its whole area lets air past).
inline AirLoad panel_air(const Panel& p,V air,double density,double inner,double outer,double open){
 if(open<=0)return skin_panel(p,air,density,inner,outer);
 const AirLoad free=free_panel(p,air,density);if(open>=1){AirLoad f=free;f.outside=outer;return f;}
 const AirLoad shut=skin_panel(p,air,density,inner,outer);return {shut.force*(1-open)+free.force*open,shut.moment*(1-open)+free.moment*open,outer};
}
// Air that crosses the open place of a panel rolls up in the hollow behind it: drag over the open area.
constexpr double HOLLOW=.025;
// Pressure in a volume behind openings, from the balance of what flows in and out. Openings: free area and pressure outside.
struct Opening {double area,pressure;};
inline double inner_pressure(const Opening* o,int n){
 double lo=1e30,hi=-1e30;for(int i=0;i<n;i++)if(o[i].area>0){lo=std::min(lo,o[i].pressure);hi=std::max(hi,o[i].pressure);}
 if(!(hi>lo))return hi<lo?0:lo;
 for(int k=0;k<24;k++){const double m=.5*(lo+hi);double flow=0;
  for(int i=0;i<n;i++)if(o[i].area>0){const double d=o[i].pressure-m;flow+=std::copysign(o[i].area*std::sqrt(std::abs(d)),d);}
  (flow>0?lo:hi)=m;}
 return .5*(lo+hi);
}
// Air taken in, slowed by a resistance and blown out again: the change of its momentum. `loss` counts in dynamic pressures of the outlet.
inline V passage(double outlet,double loss,V out,V air,double density,double inlet_pressure,double outlet_pressure){
 const double drop=inlet_pressure-outlet_pressure;if(drop<=0 || outlet<=0)return {};
 const double speed=std::sqrt(2*drop/(density*(1+loss)));return (air-out*speed)*(density*outlet*speed);
}
// The gap between a shape and the ground that moves with the air, in pieces from front to back. The pressure of the flow around the whole shape lies
// on a thin gap as it lies on a boundary layer; the coefficients here are what narrow and wide places, losses and leaks add to it. The pressure of the wake rules at its outlet, so the
// flow is worked out against the stream, and what it has lost on the way with the stream. Each call goes on from the losses of the last one.
struct Gap {double front,back,length,width,side,lip;double wall,beside;int fins;bool sharp=false,edge=false;};  // clearances, length and width, m; open height at both sides and depth of its lip, m; friction factor; pressure coefficient beside it against that of the outer flow; fins; a sharp edge at the inlet
// Under a sharp lip the air that is drawn down from above it turns the edge and narrows, like under a gate, and spreads again over about three heights.
// There it is as much faster, and the widening costs what a sudden one costs (Borda). How far it narrows depends on the gap over the depth of the air
// that wants through it (von Mises 1917): a gap that takes just what flows towards it does not narrow the stream at all.
inline double narrowed(double speed){
 static constexpr double share[]={.611,.612,.616,.622,.633,.644,.662,.687,.722,.781,1};
 const double x=std::clamp(10/std::max(1.,speed),0.,10.);const int i=std::min(9,int(x));return share[i]+(share[i+1]-share[i])*(x-i);
}
// A wall that rubs slows the air near it. Its boundary layer grows by 1.3 theta (momentum, both sides of the gap closed by one wall), until the profile
// is full: with a power law of exponent sqrt(f) the slow air then takes sqrt(f)/(1+sqrt(f)) of the gap. A widening behind such air gives back less.
// Measured on cones: 15 to 20 points of recovery less when the blockage goes from .03 to .12 (NASA CR, July 1973), 2.4 of its value per unit of
// blockage. The recovery below is that behind a smooth wall, where the profile is full at .08.
inline double thicken(double blocked,double wall,double run){const double n=std::sqrt(wall);return std::min(std::max(blocked,n/(1+n)),blocked+1.3*wall/8*run);}
inline double spoilt(double blocked){return std::clamp(1-2.4*(blocked-.0821),0.,1.);}
constexpr double GRAZE=1;   // pressure drop, in dynamic pressures of the stream, at which a slot along that stream still lets .7 of its flow through (estimate)
struct Channel {
 static constexpr int most=6,parts=4;
 double total[most*parts+1]{};bool started=false;            // total pressure at the stations, as a coefficient
 // Mean pressure coefficient under every piece.
 void solve(const Gap* g,int n,double* p){
  n=std::min(n,most);const int last=n*parts;double h[most*parts+1],u[most*parts+1],draw[most*parts]{};
  if(!started)for(double& x:total)x=1;
  for(int i=0;i<n;i++)for(int k=i?1:0;k<=parts;k++)h[i*parts+k]=std::max(.004,g[i].front+(g[i].back-g[i].front)*k/parts);
  for(int pass=started?1:80;pass>0;pass--){
   u[last]=std::sqrt(std::max(.0001,total[last]-BASE_PRESSURE));double flow=u[last]*h[last];
   for(int j=last;j>0;j--){
    const Gap& q=g[(j-1)/parts];const double mid=.5*(h[j]+h[j-1]),here=.5*(total[j]+total[j-1])-flow*flow/(mid*mid),d=q.beside-here;
    // Air slips in past the sides where the pressure is lower, and out where it is higher: an orifice, longer with a lip. The
    // stream runs along the slot, and the less it is turned into it the smaller the share of the slot that it fills.
    draw[j-1]=d/std::sqrt(std::abs(d)+GRAZE)*1.2*q.side/std::sqrt(1+.5*q.lip/std::max(.004,q.side))/q.width*q.length/parts;
    const double before=flow;flow=std::max(.02*before,flow-draw[j-1]);draw[j-1]=before-flow;u[j-1]=flow/h[j-1];}
   double t=1-(g[0].sharp?std::pow(1/narrowed(u[0])-1,2):.05)*u[0]*u[0];auto keep=[&](int j){total[j]+=.3*(std::max(BASE_PRESSURE+.01,t)-total[j]);};keep(0);
   double blocked=0;
   for(int j=0;j<last;j++){
    const Gap& q=g[j/parts];const bool step=q.edge && j && j%parts==0;const double from=step?std::max(.004,q.front):h[j];
    const double dz=q.length/parts,mid=.5*(from+h[j+1]),v=step?.5*(u[j]*h[j]+u[j+1]*h[j+1])/mid:.5*(u[j]+u[j+1]);
    if(step){          // past an open edge the gap changes at once: Borda's loss where it widens, half a dynamic pressure at most where it narrows
     const double stream=u[j]*h[j],a=stream/h[j],b=stream/from;t-=from>h[j]?(a-b)*(a-b):.5*(1-from/h[j])*b*b;}
    blocked=thicken(blocked,q.wall,dz/mid);
    t-=q.wall*(1+2*q.fins*mid/q.width)*dz/(2*mid)*v*v;
    // Air that slows down in a widening gap gets most of its pressure back, more so between fins, until the gap opens too fast.
    if(h[j+1]>from){const double m=v*mid,a=m/from,b=m/h[j+1],back=(1-.75/std::max(1,q.fins))*spoilt(blocked)*(1-ease(((h[j+1]-from)/dz-.17)/.25));t-=(1-back)*(a*a-b*b);}
    if(draw[j]>0)t-=std::min(1.,draw[j]/std::max(1e-6,u[j+1]*h[j+1]))*2*v*(v-1);          // what slipped in brings only the speed of the stream along; the rest of its momentum comes from the flow in the gap
    keep(j+1);}
  }
  started=true;const double bubble=g[0].sharp?std::min(1.,1.5*h[0]/g[0].length)*(std::pow(narrowed(u[0]),-2)-1)*u[0]*u[0]:0;
  for(int i=0;i<n;i++){p[i]=0;for(int k=0;k<parts;k++){const int j=i*parts+k;const double v=.5*(u[j]+u[j+1]);p[i]+=(.5*(total[j]+total[j+1])-v*v)/parts;}p[i]=std::clamp(p[i]-(i?0:bubble),-4.,1.);}
 }
};
}
