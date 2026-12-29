#pragma once
#include "motion.hpp"
namespace phys {
struct Material {double density,E,G,yield,hardening,ultimate,expansion,cp,conductivity;};
inline constexpr Material steel{7850,210e9,80e9,350e6,2e9,620e6,12e-6,470,45};
// Typical uniaxial room-temperature properties for a structural Al-Mg-Si alloy.
inline constexpr Material aluminium{2700,69e9,26e9,276e6,1e9,310e6,23.6e-6,896,167};
struct FrictionPair {double sticking,sliding;};
inline constexpr FrictionPair dry_steel_pair{.74,.57};
inline double rod_rate(double E,double area,double length){return E*area/length;}
// Pin-ended annulus. Johnson parabola meets Euler at half the squash load.
struct Column {
 double length,EI,critical,plastic_moment,straight,stroke;
 static Column tube(double l,double outer,double wall,double E,double yield,double seats,double crooked=0){
  double inner=outer-wall,area=pi*(outer-inner)*(outer+inner);
  double EI=E*area*(outer*outer+inner*inner)/4, squash=area*yield;
  double euler=pi*pi*EI/(l*l);
  double onset=euler<=squash*.5?euler:squash*(1-squash/(4*euler));
  if(crooked>0){
   double sum=squash+euler*(1+crooked*area*E*outer/EI);
   onset=std::min(onset,2*squash*euler/(sum+std::sqrt(sum*sum-4*squash*euler)));
  }
  return {l,EI,onset,
          yield*(4./3)*(outer*outer*outer-inner*inner*inner),
          1/(l/(E*area)+seats),std::max(0.,l-4*outer)};
 }
 // Fully plastic bending of a thin annulus: M/Mp=cos(pi*N/(2*Ny)).
 // Initial curvature is amplified by 1/(1-N/Ne) up to instability.
 double collapse(double squash,double eccentricity)const{
  double lo=0,hi=std::min(squash,pi*pi*EI/(length*length)),euler=pi*pi*EI/(length*length);
  for(int i=0;i<40;i++){double n=.5*(lo+hi);
   if(n*eccentricity<plastic_moment*std::cos(.5*pi*n/squash)*(1-n/euler))lo=n;else hi=n;}
  return .5*(lo+hi);
 }
 // Two half-spans and a central plastic hinge. Small-signal bending
 // compliance follows the unit-load integral of a sinusoidal initial bow.
 double bow2(double set)const{return .25*set*(2*length-set);}
 double rate(double set)const{return 1/(1/straight+length*bow2(set)/(2*EI));}
 double resistance(double set)const{
  return set<=0?critical:std::min(critical,plastic_moment/std::sqrt(bow2(set)));}
};
// Double angular-contact row, tangent at a representative loaded ball force.
inline double race_tilt_rate(int count,double pitch,double half_span,double angle,double effective_radius,double modulus,double force){
 double arm=pitch*std::sin(angle)+half_span*std::cos(angle);
 double hertz=(4./3)*modulus*std::sqrt(effective_radius);
 // Two Hertz contacts in series. Half of each row is loaded; mean cos² over all angles = 1/2.
 double stiffness=.75*std::cbrt(hertz*hertz*force);
 return .5*count*stiffness*arm*arm;
}
// Simply supported round pin, central bearing pressure distributed across the eye width.
inline double pin_limit(double diameter,double span,double eye,double yield){
 double plastic=yield*diameter*diameter*diameter/6;
 return 8*plastic/(2*span-eye);
}
inline double pin_membrane(double set,double span,double diameter,double E,double yield){
 double t=2*set/span,c=1/std::sqrt(1+t*t);
 double stress=std::min(yield,E*t*t*c/(1+c));
 return .5*pi*diameter*diameter*stress*t*c;
}
inline double cantilever_rate(double E,double I,double length){return 3*E*I/(length*length*length);}
inline double torsion_rate(double G,double J,double length){return G*J/length;}
inline double helix_rate(double G,double wire,double diameter,double turns){
 return G*std::pow(wire,4)/(8*turns*std::pow(diameter,3));}
inline double orifice_resistance(double density,double piston,double orifice,double cd,double v){
 return .5*density*piston*std::pow(piston/(orifice*cd),2)*v*std::abs(v);}
inline double deadband(double x,double gap){return std::copysign(std::max(0.,std::abs(x)-gap),x);}
inline double elastic(double k,double x,double rise=0){return x*(k+rise*std::abs(x));}
// Lost motion: a light unit (spring, damper, stop) between two eyes with clearance on their pins. While it pushes or pulls, the pins lie at one
// end of the clearance and bear. When its force changes sign the unit floats: nothing bears, and it moves as fast as makes its own force vanish,
// until it meets the other end. `at` is by how much the unit is longer than the distance of the pins.
struct LostMotion {double at=0;int side=1;                // the end at which it bears, 0 while it floats
 // force(length,rate): what the unit pushes with, falling with both; rate_ is that of the pins' distance.
 template<class F> double through(double distance,double rate_,double gap,double h,F&& force){
  if(gap<=0){at=0;side=1;return force(distance,rate_);}
  if(at>=gap)side=1;else if(at<=-gap)side=-1;
  if(side){at=side*gap;const double f=force(distance+at,rate_);if(f*side>=0)return f;side=0;}
  double low=-1,high=1;const double length=distance+at;
  while(force(length,high)>0 && high<100)high*=2;
  while(force(length,low)<0 && low>-100)low*=2;
  for(int k=0;k<24;k++){const double m=.5*(low+high);(force(length,m)>0?low:high)=m;}
  at=std::clamp(at+h*(.5*(low+high)-rate_),-gap,gap);return 0;
 }
};
// Integral and tangent of a rising-rate compression spring in its working range.
inline double compression_work(double k,double rise,double x){
 x=std::max(0.,x);return x*x*(.5*k+(rise/3)*x);
}
inline double compression_rate(double k,double rise,double x){return x>0?k+2*rise*x:0;}
struct Solid {
 double plastic=0,accumulated=0,fatigue=0;bool fractured=false;
 double stress(const Material& m,double strain,double delta_T, double volume,Ledger& ledger){
  if(fractured)return 0;
  double trial=m.E*(strain-plastic-m.expansion*delta_T);
  double over=std::abs(trial)-m.yield-m.hardening*accumulated;
  if(over>0){double dp=over/(m.E+m.hardening);
   ledger.deformation+=dp*(m.yield+m.hardening*(accumulated+.5*dp))*volume;
   plastic+=std::copysign(dp,trial);accumulated+=dp;
   trial-=std::copysign(m.E*dp,trial);}
  if(std::abs(trial)>=m.ultimate || fatigue>=1){fractured=true;ledger.deformation+=trial*trial/(2*m.E)*volume;return 0;}
  return trial;
 }
 void cycle(double n,double endurance){
  if(fractured || !(n>0) || !(endurance>0))return;
  fatigue=std::min(1.,fatigue+n/endurance);fractured=fatigue==1;
 }
};
// Maximum opening demand on a symmetric circular group. For four fasteners at
// (+/-r/sqrt(2), +/-r/sqrt(2)), sum(y²)=sum(z²)=2 r². Result is four times
// the largest tensile force. A closing resultant can be supported by the seat.
inline double flange_opening(double axial,double m1,double m2,double radius){
 return std::max(0.,axial+std::sqrt(2.)*(std::abs(m1)+std::abs(m2))/radius);
}
// Rigid flange with four equal axial fasteners, a circular compression seat,
// and negligible prying of the flange itself. At incipient separation the
// tension varies linearly with distance from the compression edge.
inline double seat_tension(double axial,double moment,double radius,double edge,double outer){
 if(moment*edge<=.5*axial*radius*radius)return std::max(0.,axial+2*moment*outer/(radius*radius));
 return std::max(0.,(moment+axial*edge)*(edge+outer)/(edge*edge+.5*radius*radius));
}
inline double seated_opening(double axial,double my,double mz,double radius,double edge){
 double moment=std::hypot(my,mz);if(moment==0)return std::max(0.,axial);
 double outer=radius*(std::abs(my)+std::abs(mz))/(std::sqrt(2.)*moment);
 return seat_tension(axial,moment,radius,edge,outer);
}
struct Thread {
 double pitch,diameter,mu,seat_radius,seat_mu,rate,proof,strip;
 double preload(double turns)const{
  double f=std::max(0.,turns)*pitch*rate;return f>=strip?0:std::min(f,proof);}
 double torque(double f)const{
  double t=pitch/(pi*diameter),u=mu/std::cos(pi/6);
  return f*(.5*diameter*(t+u)/(1-t*u)+seat_mu*seat_radius);}
 double loosen(double f,double slip,double cycles)const{
  // After transverse sliding, thread lead can unload the elastic grip.
  double back=pitch/(pi*diameter);
  double fraction=back/(back+mu/std::cos(pi/6)+2*seat_mu*seat_radius/diameter);
  return std::max(0.,f-rate*pitch*std::abs(slip)*cycles/(pi*diameter)*fraction);}
};
struct Joint {
 double factor=1,play=0,limit=1e30,strength=1e30,peak=0,slip=0,offset=0;bool broken=false;
 double axial_min=1e300,axial_max=-1e300,shear_squared=0,preload=-1,breakaway=-1;
 double room=0,seat=0,side=1;                          // clamped faces may slide this far each way once friction is spent; where they sit; which way they are pulled
 double give()const{return play+room;}
 double tears=1e30;                                    // m that it can be stretched for good before it parts; the way in its holes does not count
 void yield(double way){offset+=way;slip+=std::abs(way);if(std::abs(offset)-room>tears)broken=true;}
 double bound()const{return room>0 && side*seat<room?std::min(limit,friction_limit()):limit;}      // load at which the joint gives way for good, or slides in its holes
 void record(double axial,double shear){
  axial_min=std::min(axial_min,axial);axial_max=std::max(axial_max,axial);
  shear_squared=std::max(shear_squared,shear*shear);}
 void record_axis(double axial,double magnitude){
  axial_min=std::min(axial_min,axial);axial_max=std::max(axial_max,axial);
  shear_squared=std::max(shear_squared,magnitude*magnitude-axial*axial);}
 void clear_loads(){axial_min=1e300;axial_max=-1e300;shear_squared=0;}
 double shear_max()const{return std::sqrt(shear_squared);}
 bool resultant(double axial,double squared){
  axial_min=std::min(axial_min,axial);axial_max=std::max(axial_max,axial);
  shear_squared=std::max(shear_squared,squared-axial*axial);
  if(squared>peak*peak)peak=std::sqrt(squared);
  if(squared>strength*strength)broken=true;
  return !broken;
 }
 // Clamped faces under a load that keeps its line but may change its sign: once it beats their friction they go to the stop of their holes, and to the other
 // one when it has turned round. A load that only swells and fades moves them once.
 void shuffle(double load){
  if(room<=0 || std::abs(load)<=friction_limit())return;
  const double to=std::copysign(room,load);slip+=std::abs(to-seat);seat=to;}
 bool reaction(double axial,double shear){
  record(axial,shear);shuffle(shear);return accepts(axial==0?shear:(shear==0?axial:std::sqrt(axial*axial+shear*shear)));}
 double clamp_load()const{return preload>=0?preload:std::min(1.,factor*factor)*.80*strength;}
 double friction_limit()const{return breakaway>=0?breakaway:.16*clamp_load();}
 bool accepts(double force){peak=std::max(peak,std::abs(force));if(std::abs(force)>strength)broken=true;return !broken;}
};
// Sliding insert in a circular clearance hole. Inertia while free, inelastic stop.
struct Clearance {
 V position{},velocity{};
 void advance(Joint& j,V force,double mass,double h,double rate=0){
  if(j.give()<=0){position=velocity={};return;}
  double friction=j.friction_limit();
  if(dot(velocity,velocity)==0 && dot(force,force)<=friction*friction && dot(position,position)<=j.give()*j.give())return;      // friction holds it where it is
  double load=norm(force);
  V free=velocity+force*(h/mass);
  double speed=norm(free),decrement=friction*h/mass;
  velocity=speed<=decrement?V{}:free*(1-decrement/speed);
  // End-of-step force includes the unloading of the connected elastic support.
  velocity=velocity/(1+rate*h*h/mass);
  V trial=position+velocity*h;double distance=norm(trial);
  if(distance>j.give()){V n=trial/distance;trial=n*j.give();
   velocity=velocity-n*std::max(0.,dot(velocity,n));}
  if(load>friction || speed>decrement)j.slip+=norm(trial-position);
  position=trial;
 }
};
// Clearance under a constant signed tangential load. The insert starts at rest
// on reversal after seating. Return the impulse transmitted during this step.
struct InertialSeat {
 double x=0,v=0;
 double fraction(Joint& j,double f,double mass,double h){
  if(j.give()<=0 || f==0)return 1;
  double drag=std::min(std::abs(f),j.friction_limit()),extra=std::abs(f)-drag;
  if(extra<=0)return 1;
  double sign=std::copysign(1.,f),a=extra/mass,gap=std::max(0.,j.give()-sign*x);
  double u=v*sign,travel=h*(u+.5*a*h);
  if(travel<gap){
   double next=std::clamp(x+sign*travel,-j.give(),j.give());
   j.slip+=std::abs(next-x);x=next;v=(next*sign<=-j.give() && u+a*h<0)?0:sign*(u+a*h);
   return drag/std::abs(f);
  }
  double contact=gap==0?0:2*gap/(std::sqrt(u*u+2*a*gap)+u);
  j.slip+=gap;x=sign*j.give();v=0;
  return 1-extra/std::abs(f)*std::min(1.,contact/h);
 }
};
// A sliding pad follows a moving surface freely until its backing reaches the stop.
// Return the fraction of the interval supported by the stop.
inline double seat_fraction(Joint& j,double& x,double speed,double h,double force){
 if(j.give()<=0 || force<=j.friction_limit() || speed==0)return 1;
 double travel=h*speed;
 double next=std::clamp(x+travel,-j.give(),j.give());
 double motion=std::abs(next-x);j.slip+=motion;x=next;
 return 1-std::min(1.,motion/std::abs(travel));
}
// Eliminate the single bilateral row analytically. Positive velocity increases extension.
inline double scalar_load(Joint& j,double extension,double speed,double k,double c,double inverse_mass,
                          double h,double limit,double& demand){
 double x=extension-j.offset,elastic=deadband(x,j.play);demand=0;
 if(j.broken || (j.play && !elastic && std::abs(x+h*speed)<=j.play))return 0;
 k*=j.factor;double viscous=c*std::sqrt(j.factor)+h*k;
 demand=-(k*elastic+viscous*speed)/(1+h*viscous*inverse_mass);
 if(!j.accepts(demand))return 0;
 double f=std::clamp(demand,-limit,limit);
 if(f!=demand){j.yield((f-demand)/std::max(1.,k));}
 return f;
}
// The same implicit radial row, evaluated along d without normalizing d. Tangential
// damping is explicit. Return false when clearance, yielding or fracture needs the full row.
inline bool tight_radial(const Body& a,const Body& b,V ra,V rb,V d,V velocity,const Joint& joint,
                         double k,double radial_damping,double tangential_damping,double h,V& force){
 double r2=dot(d,d);
 if(r2<=1e-18 || joint.broken || joint.factor!=1 || joint.play!=0 || joint.offset!=0)return false;
 V ua=cross(ra,d),ub=cross(rb,d);
 double projected=r2*(a.im+b.im)+dot(ua,a.inv_world*ua)+dot(ub,b.inv_world*ub);
 double axial_speed=dot(d,velocity),c=radial_damping+h*k;
 double numerator=k*r2+c*axial_speed,denominator=r2+h*c*projected;
 double bound=std::min(joint.strength,joint.breakaway>=0?joint.breakaway:joint.limit);
 if(numerator*numerator*r2>bound*bound*denominator*denominator)return false;
 double scale=(tangential_damping*axial_speed*denominator-numerator*r2)/(r2*denominator);
 force=d*scale-velocity*tangential_damping;
 return true;
}
// Sequential point impulses at fixed orientations. Accumulate the common linear
// impulse and torque pair; update the relative velocity before solving each new row.
struct PairImpulseBatch {
 Body& a;Body& b;V relative,wa,wb,total{},ta{},tb{};double inverse_mass;
 PairImpulseBatch(Body& first,Body& second):a(first),b(second),relative(b.v-a.v),
   wa(a.w),wb(b.w),inverse_mass(a.im+b.im){}
 V velocity(V ra,V rb)const{return relative+cross(wb,rb)-cross(wa,ra);}
 void push(V p,V ra,V rb){
  V ma=cross(ra,p),mb=cross(rb,p);
  total+=p;ta+=ma;tb+=mb;relative+=p*inverse_mass;
  wa=wa-a.inv_world*ma;wb+=b.inv_world*mb;
 }
 void finish(){
  a.v=a.v-total*a.im;a.L=a.L-ta;a.w=wa;
  b.v+=total*b.im;b.L+=tb;b.w=wb;
 }
};
struct Row {V n,ra,rb;double error,k,c;Joint *joint;double applied=0,demand=0,compression=1e100,room=0,shortened=0;};
// A small block of bilateral distance constraints sharing the same two bodies.
// n points from a to b. Translation and rotation use the same impulse.
template<int N> inline void connect(Body& a,Body& b,Row (&rows)[N],double h,Ledger* exchange=nullptr){
 double A[N][N]{},rhs[N]{},d[N]{}; V u[N],v[N],iu[N],iv[N];
 for(int i=0;i<N;i++){
  Row& r=rows[i];auto& j=*r.joint;
  u[i]=cross(r.ra,r.n);v[i]=cross(r.rb,r.n);iu[i]=a.inv_world*u[i];iv[i]=b.inv_world*v[i];
  double rel=dot(b.v-a.v,r.n)+dot(b.w,v[i])-dot(a.w,u[i]);
  double err=deadband(r.error-j.offset,j.play);
  double k=r.k*j.factor,c=r.c*std::sqrt(j.factor);
  bool active=!j.broken && k*h+c>0 && (j.play==0 || err!=0 || std::abs(r.error-j.offset+h*rel)>j.play);
  if(!active){d[i]=0;A[i][i]=1;continue;}
  d[i]=1/(h*(k*h+c));rhs[i]=-rel-k*err/(k*h+c);
  for(int l=0;l<=i;l++)if(d[l]){
   A[i][l]=dot(r.n,rows[l].n)*(a.im+b.im)+dot(u[i],iu[l])+dot(v[i],iv[l]);}
  A[i][i]+=d[i];
 }
 // LDL^T, positive definite even for redundant elastic constraints.
 for(int i=0;i<N;i++){
  for(int j=0;j<i;j++){
   double s=A[i][j];for(int l=0;l<j;l++)s-=A[i][l]*A[j][l]*A[l][l];
   A[i][j]=s/A[j][j];rhs[i]-=A[i][j]*rhs[j];}
  for(int l=0;l<i;l++)A[i][i]-=A[i][l]*A[i][l]*A[l][l];
 }
 for(int i=N-1;i>=0;i--){rhs[i]/=A[i][i];
  for(int l=i+1;l<N;l++)rhs[i]-=A[l][i]*rhs[l];}
 // Plastic flow in series with each elastic row. Each multiplier is a
 // shortening speed. Project the dual variables using columns of the inverse
 // tangent so yielding one member redistributes force to all the others.
 bool yielding=false;
 for(int i=0;i<N;i++)yielding|=rows[i].room>0 && rhs[i]>rows[i].compression*h;
 if(yielding){
  double inv[N][N]{},flow[N]{};
  for(int i=0;i<N;i++)if(rows[i].room>0 && d[i]){
   auto& v=inv[i];v[i]=1;
   for(int j=i+1;j<N;j++)for(int k=i;k<j;k++)v[j]-=A[j][k]*v[k];
   for(int j=N-1;j>=0;j--){v[j]/=A[j][j];for(int k=j+1;k<N;k++)v[j]-=A[k][j]*v[k];}
  }
  for(int iter=0;iter<96;iter++){
   double largest=0;
   for(int i=0;i<N;i++)if(inv[i][i]>0){
    double next=std::clamp(flow[i]+(rhs[i]-rows[i].compression*h)/inv[i][i],0.,rows[i].room/h);
    double change=next-flow[i];if(change==0)continue;
    for(int j=0;j<N;j++)rhs[j]-=inv[i][j]*change;
    largest=std::max(largest,std::abs(change));flow[i]=next;
   }
   if(largest<1e-10)break;
  }
  for(int i=0;i<N;i++)rows[i].shortened=h*flow[i];
 }
 double kinetic_before=0;
 if(exchange)kinetic_before=a.kinetic()+b.kinetic();
 double initial_extension[N]{},slip_before[N]{};
 V impulse{},ta{},tb{};
 for(int i=0;i<N;i++)if(d[i]){
  auto& r=rows[i];Joint& j=*r.joint;double f=rhs[i]/h;
  if(exchange){initial_extension[i]=deadband(r.error-j.offset,j.play);slip_before[i]=j.slip;}
  r.demand=f;if(!j.accepts(f))continue;
  double limited=std::clamp(f,-j.limit,j.limit);
  if(limited!=f){j.yield((limited-f)/std::max(1.,r.k*j.factor));}
  r.applied=limited;double t=limited*h;impulse+=r.n*t;ta+=u[i]*t;tb+=v[i]*t;
 }
 a.impulse(-impulse,-ta);b.impulse(impulse,tb);
 if(exchange){
  double elastic_change=0,heat=0,fracture=0;
  for(int i=0;i<N;i++)if(d[i]){
   auto& r=rows[i];auto& j=*r.joint;
   double rate=dot(b.velocity(r.rb)-a.velocity(r.ra),r.n);
   rate+=r.shortened/h;
   double initial=initial_extension[i],end=j.broken?0:deadband(r.error-j.offset+h*rate,j.play);
   elastic_change+=.5*r.k*j.factor*(end*end-initial*initial);
   if(j.broken)fracture+=.5*r.k*j.factor*initial*initial;
   else heat+=h*r.c*std::sqrt(j.factor)*rate*rate+j.limit*(j.slip-slip_before[i]);
  }
  for(auto& r:rows)fracture+=r.applied*r.shortened;
  exchange->heat+=heat;exchange->deformation+=fracture;
  exchange->numerical+=kinetic_before-a.kinetic()-b.kinetic()-elastic_change-heat-fracture;
 }
}
struct Rotor {double inertia=1,speed=0,angle=0;
 void kick(double impulse){speed+=impulse/inertia;}
 void advance(double h){angle+=speed*h;}
 double energy()const{return .5*inertia*speed*speed;}
};
// Generalized contact Jacobian for an axial rotor on a rigid support.
// Absolute spin and support motion use conjugate moment arms.
struct AxialPoint {
 Body& base;Rotor* spin;V axis,radial,arm;
 V velocity()const{return base.velocity(arm)+(spin?cross(axis,radial)*(spin->speed-dot(base.w,axis)):V{});}
 double inverse_mass(V d)const{
  double s=spin?dot(cross(radial,d),axis):0;V m=cross(arm,d)-axis*s;
  return base.im+dot(m,base.inv_world*m)+(spin?s*s/spin->inertia:0);
 }
 void push(V j){
  double s=spin?dot(cross(radial,j),axis):0;
  base.impulse(j,cross(arm,j)-axis*s);if(spin)spin->kick(s);
 }
};
inline double couple(Rotor& a,Rotor& b,double ratio,double max_impulse,Ledger& loss){
 double rel=a.speed-ratio*b.speed, inv=1/a.inertia+ratio*ratio/b.inertia;
 double j=std::clamp(rel/inv,-max_impulse,max_impulse);
 a.kick(-j);b.kick(ratio*j);loss.heat+=j*(rel-.5*j*inv);return j;
}
// Friction coupling A:B, ideal ratio r, mesh efficiency, then a Kelvin-Voigt
// shaft B:C. Solve the two impulse equations together (backward Euler).
struct TorsionStep {double clutch,mesh,elastic,heat;};
inline TorsionStep coupled_shaft(const Rotor& a,const Rotor& b,double c,double inv_c,
 double r,double efficiency,double capacity,double twist,double k,double damping,double h){
 const double ia=1/a.inertia,ib=1/b.inertia,hd=h*(damping+h*k);
 const double den=1+hd*(ib+inv_c);
 const double base=(h*k*twist+hd*(b.speed-c))/den,share=hd*ib/den;
 const double mismatch=a.speed-r*(b.speed-ib*base);
 // The sign of the work at B selects the forward or back-driven efficiency.
 const double eta=std::clamp(efficiency,1.e-6,1.);
 const bool driving=r*mismatch*(b.speed-ib*base)>=0;
 double j=0,m=0,p=0,wb=0;
 for(int pass=0;pass<2;pass++){
  bool forward=pass?!driving:driving;
  double effective=forward?r*eta:r/eta;
  j=std::clamp(mismatch/(ia+r*effective*ib*(1-share)),-capacity,capacity);
  m=effective*j;p=base+share*m;wb=b.speed+ib*(m-p);
  if((r*j*wb>=0)==forward || j==0 || eta==1)break;
  if(pass){
   // Mesh friction holds B at zero between the two sliding branches.
   wb=0;j=std::clamp(a.speed/ia,-capacity,capacity);
   p=(h*k*twist-hd*c)/(1+hd*inv_c);m=p-b.speed/ib;
  }
 }
 const double wa=a.speed-ia*j,wc=c+inv_c*p,v=wb-wc;
 const double heat=j*(wa-r*wb)+(r*j-m)*wb+h*damping*v*v+
   .5*(ia*j*j+ib*(m-p)*(m-p)+inv_c*p*p+k*h*h*v*v);
 return {j,m,p,std::max(0.,heat)};
}
inline double shaft(double twist,double relative,double k,double c,double inv,double h){
 return -(k*twist+(c+h*k)*relative)/(1+h*(c+h*k)*inv);}
inline double friction_stop(double momentum,double capacity){return std::clamp(momentum,-capacity,capacity);}
inline double sample(const double* x,const double* y,int n,double v){
 int i=1;while(i<n && x[i]<v)i++;
 if(i==n)return y[n-1];
 if(v<=x[0] || x[i]<=x[i-1])return y[0];
 double t=(v-x[i-1])/(x[i]-x[i-1]);return y[i-1]+t*(y[i]-y[i-1]);}
inline double relax(double from,double to,double h,double tau){return from+(to-from)*h/(tau+h);}
}
