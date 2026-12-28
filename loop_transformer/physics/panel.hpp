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
inline double passage_speed(double loss,double density,double inlet_pressure,double outlet_pressure){
 const double drop=inlet_pressure-outlet_pressure;return drop>0?std::sqrt(2*drop/(density*(1+loss))):0;}
inline V passage(double outlet,double loss,V out,V air,double density,double inlet_pressure,double outlet_pressure){
 const double drop=inlet_pressure-outlet_pressure;if(drop<=0 || outlet<=0)return {};
 const double speed=std::sqrt(2*drop/(density*(1+loss)));return (air-out*speed)*(density*outlet*speed);
}
// The gap between a shape and the ground that moves with the air, in pieces from front to back. The pressure of the flow around the whole shape lies
// on a thin gap as it lies on a boundary layer; the coefficients here are what narrow and wide places, losses and leaks add to it. The pressure of the wake rules at its outlet, so the
// flow is worked out against the stream, and what it has lost on the way with the stream. Each call goes on from the losses of the last one.
struct Gap {
 double front,back,length,width;    // clearances at its ends, m
 double side,lip;                   // open height at both sides and depth of its lip, m
 double wall;int fins;bool sharp=false,edge=false;      // friction factor; plates along the stream; a sharp lip at its front; an open edge there
 double along[5]{1,1,1,1,1};        // speed over that of the stream at its ends and at three stations between them that the flow about the whole shape gives with a plain gap and free sides
 double aside[5]{};                 // the same for the speed at which air comes in at both sides there
 double even[2]{};                  // clearances at its ends of the plain gap which that flow belongs to; none: that at the front of the first piece
};
// Under a sharp lip the air that is drawn down from above it turns the edge and narrows, like under a gate, and spreads again over about three heights.
// There it is as much faster, and the widening costs what a sudden one costs (Borda). How far it narrows depends on the gap over the depth of the air
// that wants through it (von Mises 1917): a gap that takes just what flows towards it does not narrow the stream at all.
inline double contraction(double open){        // by the share of the way that is open
 static constexpr double share[]={.611,.612,.616,.622,.633,.644,.662,.687,.722,.781,1};
 const double x=std::clamp(10*open,0.,10.);const int i=std::min(9,int(x));return share[i]+(share[i+1]-share[i])*(x-i);
}
inline double narrowed(double speed){return contraction(1/std::max(1.,speed));}
// A wall that rubs slows the air near it. Its boundary layer grows by 1.3 theta (momentum, both sides of the gap closed by one wall), until the profile
// is full: with a power law of exponent sqrt(f) the slow air then takes sqrt(f)/(1+sqrt(f)) of the gap. A widening behind such air gives back less.
// Measured on cones: 15 to 20 points of recovery less when the blockage goes from .03 to .12 (NASA CR, July 1973), 2.4 of its value per unit of
// blockage. The recovery below is that behind a smooth wall, where the profile is full at .08.
inline double thicken(double blocked,double wall,double run){const double n=std::sqrt(wall);return std::min(std::max(blocked,n/(1+n)),blocked+1.3*wall/8*run);}
inline double spoilt(double blocked){return std::clamp(1-2.4*(blocked-.0821),0.,1.);}
// Air at the sides of the gap has to be set moving across it while the stream takes it along (Widnall and Barrows, 1970): its speed w grows linearly
// from the middle to the edge, so the mean over the width b on each side of the middle needs (2/3) b u dw/dx of the pressure between beside and below. The
// flow along the gap grows by what comes in, w h / b per length. The shape drives air through the gap as well, by its thickness: that flow is known for an even
// gap with free sides, and the balance is written for what differs from it by losses, skirts, a widening and the pressure of the wake at the outlet. Together:
// one equation of second order for the flow along the gap.
constexpr double GROUND_RUB=.008;                 // twice the friction coefficient of a plain ground, as `wall` of a gap
constexpr double REGAIN=.85;  // share of the ideal pressure rise of a plane diffuser behind thin slow air (Reneau, Johnston and Kline, 1967)
constexpr double STILL=.02;      // speed of dead water over that of the stream, so that a share of it can still be worked out
constexpr double SOLVED_GAP=.02;  // least clearance for which the flow about a whole shape is worked out (hull.hpp)
struct Channel {
 static constexpr int most=6,parts=4,stations=most*parts+1;
 double total[stations]{},flow[stations]{};bool started=false;            // total pressure as a coefficient and flow per width, over the speed of the stream, at the stations
 struct Line {int last;double h[stations],dz[stations],half[stations],enter[stations],leave[stations],along[stations],aside[stations],plain[stations];};
 static Line line(const Gap* g,int n){
  Line l{};l.last=n*parts;
  for(int j=0;j<=l.last;j++){const int i=std::min(n-1,j/parts),k=j-i*parts;const Gap& q=g[i];const bool seam=j && j<l.last && j%parts==0;const Gap& was=g[seam?i-1:i];
   auto mean=[&](double a,double b){return seam?.5*(a+b):a;};
   l.h[j]=std::max(.004,seam?was.back:q.front+(q.back-q.front)*k/parts);l.dz[j]=q.length/parts;l.half[j]=.5*mean(q.width,was.width);l.along[j]=mean(q.along[k],was.along[parts]);l.aside[j]=mean(q.aside[k],was.aside[parts]);
   l.plain[j]=q.even[0]>0 && q.even[1]>0?std::max(.004,q.even[0]+(q.even[1]-q.even[0])*k/parts):std::max(.004,g[0].front);
   // The flow about the shape is solved down to an even gap of 2 cm. Where the line of that gap runs closer to the ground than this and the underside itself does not, as below a tail
   // that rises, the flow of 2 cm goes with 2 cm.
   l.plain[j]=std::max(l.plain[j],std::min(SOLVED_GAP,l.h[j]));
   // What the slot costs beyond the free edge of the flow about the shape. Air that comes in narrows under the edge as under a gate; its speed goes into the
   // vortex that rolls up behind the edge and does not come back as pressure.
   // Air that leaves narrows by how much of the height is shut (von Mises), and what the faster jet holds is gone. A lip makes the way longer.
   const double side=std::max(.004,mean(q.side,was.side)),lip=mean(q.lip,was.lip),r=std::min(1.,side/l.h[j]),in=1/(.611*r),out=1/(r*contraction(r)),longer=1+.5*lip/side;
   l.enter[j]=(in*in-1)*longer;l.leave[j]=(out*out-1)*longer;}
  return l;}
 // The height that the stream fills. It follows a widening gap whole up to 20 degrees and not at all beyond 40; the rest is dead water, which has the pressure of the stream beside it.
 // Those angles hold for a stretch 4.4 times as long as its throat is high (the bodies of LAWS-panel.md). A longer one stands less: the angle falls with the root of its length over its
 // throat (Kline's line in Reneau, Johnston and Kline, 1967).
 static void fill(Line& l,const Gap* g){
  double was=l.h[0],throat=was;                      // height of the gap at the station before and at the front of the piece
  for(int j=0;j<l.last;j++){const Gap& q=g[j/parts];const double raw=l.h[j+1];double live=l.h[j];
   if(j%parts==0){if(q.edge && j)live=was=std::max(.004,q.front);throat=was;}
   if(raw>was)live+=(raw-was)*(1-ease(((raw-was)/l.dz[j]/std::min(1.,std::sqrt(4.4*throat/q.length))-.36)/.48));
   was=raw;l.h[j+1]=std::min(raw,live);}
 }
 // Mean pressure coefficient under every piece. `wake`: that of the air into which the gap opens at its end.
 void solve(const Gap* g,int n,double* p,double wake=BASE_PRESSURE){
  n=std::min(n,most);Line l=line(g,n);fill(l,g);const int last=l.last;const double *h=l.h,*dz=l.dz,*half=l.half,*along=l.along;double u[stations],ahead[stations]{},need[stations]{};      // `need`: the speed at which air has to come in for the flow about the shape
  for(int j=0;j<last;j++)need[j]=half[j]*(along[j+1]*l.plain[j+1]-along[j]*l.plain[j])/(.5*(l.plain[j]+l.plain[j+1])*dz[j]),ahead[j]=need[j]-.5*(l.aside[j]+l.aside[j+1]);      // what comes in below a round front or past the end of the gap and not at the sides
  if(!started)for(int j=0;j<=last;j++){total[j]=1;flow[j]=h[last];}
  // Losses and flow hold each other: what the flow has lost on its way decides how much of it still gets out against the pressure of the wake. So one step of Newton takes both at
  // once, (flow, total) at every station, with two equations each: the sides below, and the loss from the station before. At the outlet the pressure is that of the wake.
  for(int pass=started?12:200;pass>0;pass--){
   for(int j=0;j<=last;j++)u[j]=flow[j]/h[j];
   double fall[stations],way[stations],down[stations],rest[stations];      // after elimination: d flow[j] = way - fall d flow[j+1], d total[j] = rest - down d flow[j+1]
   const double lost=g[0].sharp?std::pow(1/narrowed(u[0])-1,2):.05;
   double tf=2*lost*u[0]/h[0],tt=0,tp=0,tr=1-lost*u[0]*u[0]-total[0],blocked=0;      // the total at this station: d total + tf d flow = tt d total[j-1] + tp d flow[j-1] + tr
   for(int j=0;j<=last;j++){
    const double speed=u[j];double a=0,b,c=0,f,one=1;
    if(j<last){
     // Speeds w before and behind the station come from the change of the flow. Their difference from those of the flow about the shape is what the difference in pressure has to set moving.
     const double in=j?half[j]/(.5*(h[j]+h[j-1])*dz[j-1]):0,out=half[j]/(.5*(h[j]+h[j+1])*dz[j]),w0=j?in*(flow[j]-flow[j-1]):0,w1=out*(flow[j+1]-flow[j]);
     const double r0=j?need[j-1]:0,r1=need[j],side=w1-ahead[j],k=side>0?l.enter[j]:l.leave[j],bent=2*k*std::abs(side);
     const double m=along[j]*half[j]*2/3/(j?.5*(dz[j]+dz[j-1]):.5*dz[j]);
     f=m*(w1-w0-r1+r0)-(1-along[j]*along[j]-total[j]+speed*speed-k*side*std::abs(side));a=j?m*in:0;c=(m+bent)*out;b=-m*(in+out)-2*speed/h[j]-bent*out;
    }else{f=total[j]-speed*speed-wake;b=-2*speed/h[j];}
    // A flow that has lost too much stands still: dead water, which neither runs on nor back.
    if(flow[j]<=STILL*h[j]*(1+1e-9) && f<0){a=c=one=f=0;b=-1;}
    // Rows: a df[-1] + b df + dt + c df[+1] = -f, and that of the total. Put in what the station before gives.
    const double bb=b-(j?a*fall[j-1]:0),ff=-f-(j?a*way[j-1]:0),tb=tf+(j?tp*fall[j-1]+tt*down[j-1]:0),tg=tr+(j?tp*way[j-1]+tt*rest[j-1]:0);      // dt = tg - tb df
    const double d=bb-one*tb;fall[j]=c/d;way[j]=(ff-one*tg)/d;down[j]=-tb*fall[j];rest[j]=tg-tb*way[j];
    if(j==last)break;
    const Gap& q=g[j/parts];const bool step=q.edge && j && j%parts==0;const double from=step?std::max(.004,q.front):h[j];
    const double mid=.5*(from+h[j+1]),v=step?.5*(flow[j]+flow[j+1])/mid:.5*(u[j]+u[j+1]),v0=step?.5/mid:.5/h[j],v1=step?.5/mid:.5/h[j+1];      // v0, v1: change of v with the flow at both ends
    double edge=0;
    if(step){          // past an open edge the gap changes at once: Borda's loss where it widens, half a dynamic pressure at most where it narrows
     const double x=u[j],y=flow[j]/from;edge=from>h[j]?(x-y)*(x-y):.5*(1-from/h[j])*y*y;}
    blocked=thicken(blocked,q.wall,dz[j]/mid);
    // Friction on the skin and its fins, and on the ground, which moves with the stream: it drags slow air along.
    const double rub=GROUND_RUB*dz[j]/(2*mid);double square=q.wall*(1+2*q.fins*mid/q.width)*dz[j]/(2*mid);
    // Air that slows down in a widening gap gets most of its pressure back.
    if(h[j+1]>from)square+=(1-REGAIN*spoilt(blocked))*(mid*mid/(from*from)-mid*mid/(h[j+1]*h[j+1]));
    const double t=total[j]-edge-square*v*v-rub*(v-1)*std::abs(v-1),dv=2*square*v+2*rub*std::abs(v-1);
    double next=t,keep=1,s0=0,s1=0;
    // What came in still has the total pressure of the stream, but for what it lost at the edge; it mixes with the flow in the gap.
    if(const double gain=flow[j+1]-flow[j];gain>0){
     const double w=std::max(0.,gain*half[j]/(mid*dz[j])-ahead[j]),share=gain/flow[j+1],spent=l.enter[j]*w*w,here=.5*(total[j]+total[j+1])-v*v,beside=std::sqrt(std::max(0.,1-here-spent)),slip=(v-beside)*(v-beside),mix=share*(1-share);
     next+=share*(1-spent-t)-mix*slip;keep=1-share;
     // its change with the flow at both ends
     const double rise=2*l.enter[j]*w*half[j]/(mid*dz[j]),bend=beside>1e-3?.5/beside:0,by=1-spent-t-(1-2*share)*slip;
     s0=-by/flow[j+1]+share*rise-mix*2*(v-beside)*(v0-bend*(rise+2*v*v0));s1=by*flow[j]/(flow[j+1]*flow[j+1])-share*rise-mix*2*(v-beside)*(v1+bend*(rise-2*v*v1));}
    tf=keep*dv*v1-s1;tp=-keep*(dv*v0+2*edge/flow[j])+s0;tt=keep;tr=next-total[j+1];}
   double df[stations],dt[stations],largest=0;df[last]=way[last];dt[last]=rest[last];
   for(int j=last-1;j>=0;j--)df[j]=way[j]-fall[j]*df[j+1],dt[j]=rest[j]-down[j]*df[j+1];
   for(int j=0;j<=last;j++)largest=std::max(largest,std::abs(df[j])/std::max(flow[j],h[j]));
   const double part=largest>.3?.3/largest:1;
   for(int j=0;j<=last;j++)flow[j]=std::max(STILL*h[j],flow[j]+part*df[j]),total[j]+=part*dt[j];
   if(largest<(started?1e-3:1e-7))break;
  }
  for(int j=0;j<=last;j++)u[j]=flow[j]/h[j];
  started=true;const double bubble=g[0].sharp?std::min(1.,1.5*h[0]/g[0].length)*(std::pow(narrowed(u[0]),-2)-1)*u[0]*u[0]:0;
  for(int i=0;i<n;i++){p[i]=0;for(int k=0;k<parts;k++){const int j=i*parts+k;const double v=.5*(u[j]+u[j+1]);p[i]+=(.5*(total[j]+total[j+1])-v*v)/parts;}p[i]=std::clamp(p[i]-(i?0:bubble),-4.,1.);}
 }
};
}
