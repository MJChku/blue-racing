#include "internal.hpp"

namespace {
RoundedDisc shape(const Car& c,int i){
 const auto& s=c.setup->s;double r=s.tyre_radius[i];
 return {c.hub(i),basis(c.orient(i)).x,r,std::min(r,.5*s.tyre_width[i])};
}
AxialPoint response(Car& c,int i,const RoundedDisc& s,V point){
 auto& corner=c.c[i];Body& b=corner.flex||corner.detached?corner.loose:corner.b;
 return {b,corner.detached?nullptr:&corner.spin,s.axis,point-s.centre,point-b.p};
}
void hub_load(Car& c,int i,V axis,V force){
 if(c.c[i].flex || c.c[i].detached)return;
 double axial=dot(force,axis);double transverse=norm(force-axis*axial);
 axial*=i%2?-1:1;
 c.joints[J_hub+i].reaction(axial,transverse);c.joints[J_wheel+i].reaction(axial,transverse);
}
double radial_rate(const Car& c,int i){
 auto& t=c.c[i];auto& s=c.setup->s;
 return std::max(1.,s.tyre_carcass_rate[i]*((t.burst?.13:.45)+(t.burst?.87:.55)*t.pressure/std::max(1.,s.tyre_pressure[i])));
}
}
static V wheel_momentum(const Car& c,int i){
 auto& t=c.c[i];auto& s=c.setup->s;V axis=t.b.R*c.setup->c[i].axis;
 return (t.b.w-axis*dot(t.b.w,axis))*s.wheel_diam_inertia[i]+axis*(s.wheel_spin_inertia[i]*(t.spin.speed+.015*dot(t.b.w,axis)));
}
void World::start_seats(Car& c){
 for(int i=0;i<4;i++){
  auto& t=c.c[i];auto& b=t.balance;b.active=!t.flex && !t.detached && c.setup->s.wheel_mass[i]>0;
  if(!b.active)continue;
  b.v=t.b.velocity(c.hub(i)-t.b.p);b.L=wheel_momentum(c,i);b.force=b.moment={};b.loaded=false;
 }
}
void World::finish_seats(Car& c,double h){
 for(int i=0;i<4;i++){
  auto& t=c.c[i];auto& b=t.balance;if(!b.active)continue;b.active=false;
  if(!b.loaded || t.flex || t.detached)continue;
  auto& s=c.setup->s;M axes=basis(c.orient(i));V outward=axes.x*(i%2?-1.:1.);
  V dv=t.b.velocity(c.hub(i)-t.b.p)-b.v;
  V f=b.force-(dv/h+V{0,G,0})*s.wheel_mass[i],moment=b.moment-(wheel_momentum(c,i)-b.L)/h;
  b.force=f;b.moment=moment;
  if(seats(c,i,f,moment,axes,outward)&2){auto& rim=c.joints[J_wheel+i];rim.slip+=rim.give()*std::abs(t.spin.speed)*h;}
 }
}
// What the two flanges of a wheel carry: `f` and `moment` about the hub centre, from the wheel on the car.
// `torque` about the axle goes from the rim to the hub through the nuts alone. Returns which of the two slide: 1 the housing, 2 the rim.
unsigned World::seats(Car& c,int i,V f,V moment,const M& axes,V outward,double torque){
  auto& s=c.setup->s;double axial=dot(f,outward),shear=norm(f-outward*axial);unsigned slides=0;
  for(int which=0;which<2;which++){
   // The four 35 mm screws enter from the inboard face at x=.855.
   // Moment is about the bearing housing face (.915 - half its width).
   // The nut heads lie outboard of the interface. Its compression face
   // is the 11 mm hub flange plus the disc bell at x=.95 m.
   double seat=which==0?.889:.9505+s.wheel_offset[i];
   V m=moment+cross(outward*(std::abs(s.wheel_pos[3*i])+s.wheel_offset[i]-seat),f);
   double my=dot(m,axes.y),mz=dot(m,axes.z);
   double open=which==0?seated_opening(axial,my,mz,.056,.066):seat_tension(axial,std::hypot(my,mz),.056,.074,.056);
   auto& j=c.joints[(which==0?J_hub:J_wheel)+i];const double pushed=which==0?shear:std::hypot(shear,torque/.056);j.record(axial,pushed);
   // The seated faces react transverse load by friction before the
   // fasteners bear in their holes. Preserve the full external telemetry.
   double clamped=std::max(0.,1-std::max(0.,axial)/std::max(1.,j.clamp_load()));
   double bearing=std::max(0.,pushed-clamped*j.friction_limit()-.16*std::max(0.,-axial));
   j.accepts(std::hypot(bearing,.6*open));  // assembly supplies the shear ultimate
   if(bearing>0)slides|=1u<<which;
  }
  return slides;
}
// Once a folded suspension drives the inboard shoulder into the arch, the
// housing reacts against the wheel at that point, bypassing the flange.
void Car::arch_support(int i,double h){
 auto& t=c[i];auto& s=setup->s;const auto& a=setup->c[i];
 // Track the outer ball joint through steer and bump. The arm swings on
 // its two inboard pivots. Only displacement outside this sweep closes the liner.
 V travel=t.b.point(a.out[0]-t.centre)-body.point(a.out[0]-cg);
 double dx=dot(travel,body.R.x),dz=dot(travel,body.R.z),dy=dot(travel,body.R.y);
 V arm=a.out[0]-(a.in[0]+a.in[1])*.5;
 if(std::abs(arm.x)>.10)dx+=(2*arm.y+dy)*dy/(2*arm.x);
 V axle=transpose(body.R)*(t.b.R*a.axis);
 // The intact tie geometry limits steering. A corner with missing links
 // can also enter the liner by rotating about a ball joint that stayed put.
 bool free_angle=t.astray;
 if(!t.detached && !free_angle && std::abs(dx)+std::abs(dz)<.008){for(auto& stroke:t.arch_stroke)heat+=stroke.release();return;}
 V intrusion=body.R.x*dx+body.R.z*dz;auto disc=shape(*this,i);
 V swept=disc.axis;
 if(free_angle && !t.detached){
  double d=i<2 && std::abs(s.rack_per_rad[0])>1e-6?std::min(1.2,std::abs(s.rack_max[0]/s.rack_per_rad[0])):0;
  double wb=std::abs(s.wheel_pos[2]-s.wheel_pos[8]),track=std::abs(a.hub.x);
  double yaw=std::atan2(std::sin(d)*wb,std::max(.01,std::cos(d)*wb-track*std::sin(d)))+.04;
  double z=clip(std::atan2(axle.z,axle.x),-yaw,yaw),camber=clip(axle.y,-.18,.18);
  double ca=std::sqrt(1-camber*camber);swept=body.R*V{ca*std::cos(z),camber,ca*std::sin(z)};
 }
 double scale=std::abs(s.wheel_pos[3*i])/.98;
 if(scale<=0)return;
 // The full-width tub stops at its subframe mounts. At the axle only
 // the local spaceframe is behind the liner, especially at the rear.
 double front=s.wheel_pos[2],rear=s.wheel_pos[8];
 Box tub{V{0,.39,(front*1.144/1.40+rear*.82/1.40)*.5}-cg,
         {.75*scale,.29,(front*1.144/1.40-rear*.82/1.40)*.5}};
 Box frame{V{0,.39,s.wheel_pos[3*i+2]}-cg,{(i<2?.57:.53)*scale,.25,.27}};
 auto push=[&](int layer,const Box& housing,double k,double mu){
  Touch hit;auto& stroke=t.arch_stroke[layer];
  if(!cylinder_box(disc,housing,body,hit)){heat+=stroke.release();return;}
  if(!t.detached){
   double extra=0;
   if(free_angle){auto extent=[&](V axis){double u=dot(hit.normal,axis);return disc.edge*std::abs(u)+disc.radius*std::sqrt(std::max(0.,1-u*u));};
    // The catalogue liner radius is 390 mm. Unused radial clearance
    // remains available when the tilted shoulder passes behind its edge.
    extra=std::max(0.,extent(disc.axis)-extent(swept)-std::max(0.,.390-s.tyre_radius[i]));}
   hit.depth=std::min(hit.depth,extra-dot(intrusion,hit.normal)-.008);
   if(hit.depth<=0){heat+=stroke.release();return;}
  }
  V p=hit.point;AxialPoint wall{body,nullptr,{}, {},p-body.p};auto moving=response(*this,i,disc,p);
  auto contact=stroke.apply(moving,wall,hit.normal,hit.depth,k,650,mu,h);
  if(t.balance.active){
   t.balance.force+=contact.impulse/h;t.balance.moment+=cross(p-disc.centre,contact.impulse)/h;
  }
  heat+=contact.support.heat;shell_elastic+=contact.support.elastic;
 };
 push(0,tub,radial_rate(*this,i),.45);push(1,frame,radial_rate(*this,i),.45);
 disc.edge=.5*(i<2?.241:.292);disc.radius=s.tyre_radius[i]*(.254/.356);
 push(2,tub,5.5e6,.22);push(3,frame,5.5e6,.22);
}
void World::release_treads(int removed){
 // A contact patch that leaves either shoulder releases its remaining strain locally.
 auto expired=[&](TreadContact& p){
  if(removed<0 && !cars[p.car_a].stepping)return false;
  if(removed<0 && p.live){p.live=false;return false;}
  if(removed>=0 && p.car_a!=removed && p.car_b!=removed)return false;
  double heat=.5*p.region.release();
  for(int id:{p.car_a,p.car_b}){
   cars[id].heat+=heat;
   if(removed>=0)cars[id].shell_elastic=std::max(0.,cars[id].shell_elastic-heat);
  }
  return true;
 };
 tread_contacts.erase(std::remove_if(tread_contacts.begin(),tread_contacts.end(),expired),tread_contacts.end());
}
// The visible section reaches maximum width 45% of the way from bead
// seat to tread. A rounded shoulder meets the belt at that measured radius.
static double shoulder_round(const RoundedDisc& a){return std::min(a.edge,.55*(a.radius-a.radius*.254/.356));}
bool shoulder_touch(const RoundedDisc& a,const RoundedDisc& b,Touch& hit){
 V delta=a.centre-b.centre;double bound=a.radius+a.edge+b.radius+b.edge;
 if(dot(delta,delta)>bound*bound)return false;          // most pairs are far apart
 bound=std::hypot(a.radius,a.edge)+std::hypot(b.radius,b.edge);
 if(dot(delta,delta)>bound*bound)return false;
 auto A=a,B=b;A.edge=shoulder_round(a);B.edge=shoulder_round(b);
 double wa=a.edge-A.edge,wb=b.edge-B.edge;
 if(wa+wb<=0)return disctouch(a,b,hit);
 // Take facing meridians when the axial bands are separated. If they
 // overlap, take a plane within both bands (exact for parallel axles).
 double da=dot(delta,a.axis),db=dot(delta,b.axis);
 A.centre+=a.axis*(-wa*clip(da/(wa+wb),-1.,1.));
 B.centre+=b.axis*(wb*clip(db/(wa+wb),-1.,1.));
 return disctouch(A,B,hit);
}
// The exposed sidewall can reach the other door between its arches before
// either opposing shoulder arrives. Use the outer rubber bulge, above the bead.
bool door_touch(const RoundedDisc& disc,const Car& other,int& face,Touch& touch){
 const auto& s=other.setup->s;
 V centre=transpose(other.body.R)*(disc.centre-other.origin());
 double side=std::copysign(1.,centre.x),span=side>0?s.hull[3]:-s.hull[0];
 double skin=span*(1.070/1.10),zmid=(.97-.66)*.5;
 if(std::abs(centre.x)<skin-disc.edge || std::abs(centre.x)>skin+disc.radius ||
    std::abs(centre.z-zmid)>.815+disc.radius || std::abs(centre.y-.51)>.31+disc.radius)return false;
 face=side>0?0:1;
 if(other.setup->door_slot[face]<0 || !alive(other,J_aero+13+face))return false;
 M frame{other.body.R.x*side,other.body.R.y,other.body.R.z*side};
 V normal=frame.x;double c=dot(disc.axis,normal);
 double section=shoulder_round(disc);
 if(section<=0)return false;
 double radius=disc.radius-section;
 V ring=disc.centre-disc.axis*std::copysign(disc.edge-section,c);
 V plane=other.origin()+other.body.R*V{skin*side,.51,zmid};
 if(!ring_plate(transpose(frame)*(ring-plane),transpose(frame)*disc.axis,radius,section,.31,.815,touch))return false;
 touch.point=plane+frame*touch.point;touch.normal=frame*touch.normal;return true;
}
static void wheel_door(World& w,Car& a,int i,const RoundedDisc& disc,Car& other){
 int face;Touch touch;if(!door_touch(disc,other,face,touch))return;
 V point=touch.point,normal=touch.normal;
 // The installed 40 x 4 mm steel intrusion tube spans the distance
 // between its bracket centres. Local casing and door flex in series.
 constexpr double I=pi*(.020*.020*.020*.020-.016*.016*.016*.016)/4;
 constexpr double door=48*205e9*I; // 1 m simply supported span
 double k=1/(1/door+1/radial_rate(a,i));
 auto& contacts=w.tread_contacts;
 auto patch=std::find_if(contacts.begin(),contacts.end(),[&](const TreadContact& p){
  return p.car_a==a.id && p.car_b==other.id && p.wheel_a==i && p.wheel_b==4+face;});
 if(patch==contacts.end()){contacts.push_back({a.id,other.id,i,4+face,{},true});patch=contacts.end()-1;}
 patch->live=true;
 auto hit=patch->region.apply(response(a,i,disc,point),{other.body,nullptr,{},{},point-other.body.p},
            normal,touch.depth,k,325,.52,w.clock.step);
 patch->force=hit.support.impulse/w.clock.step;
 other.door_force[face]+=hit.impulse/(-w.clock.step);
 hub_load(a,i,disc.axis,hit.impulse/w.clock.step);
 a.heat+=.5*hit.support.heat;other.heat+=.5*hit.support.heat;
 a.shell_elastic+=.5*hit.support.elastic;other.shell_elastic+=.5*hit.support.elastic;
 if(hit.support.impulse>0){a.struck=other.struck=true;w.report(a,other.id,point,{hit.closing,hit.support.impulse});}
}
// Radial engagement of two finite barrels. Intersect their axial spans
// before testing the radius at the shared section. This leaves the bores open.
bool barrel_touch(const RoundedDisc& a,const RoundedDisc& b,Touch& hit){
 V axis=unit(a.axis+b.axis*std::copysign(1.,dot(a.axis,b.axis)));
 double ca=dot(a.axis,axis),cb=dot(b.axis,axis),d=dot(b.centre-a.centre,axis);
 double lo=std::max(-a.edge*ca,d-b.edge*std::abs(cb)),hi=std::min(a.edge*ca,d+b.edge*std::abs(cb));
 if(hi<=lo)return false;
 auto radius=[](double seat,double u){
  // Bead flange, taper and drop centre from the catalogue section.
  return seat*(.90+.07*clip((u-.45)/(.84-.45),0.,1.)+.075*clip((u-.84)/(.95-.84),0.,1.));
 };
 double best=0;
 auto sample=[&](double x){double qa=x/ca,qb=(x-d)/cb;
  V A=a.centre+a.axis*qa,B=b.centre+b.axis*qb,delta=A-B;double r=norm(delta);
  if(r<1e-8)return;
  double ra=radius(a.radius,std::abs(qa)/a.edge),rb=radius(b.radius,std::abs(qb)/b.edge);
  double depth=ra+rb-r;if(depth<=best)return;
  V n=delta/r;best=depth;hit={(A+B+n*(rb-ra))*.5,n,depth};
 };
 for(double x:{lo,.5*(lo+hi),hi})sample(x);
 for(double u:{-.95,-.84,-.45,.45,.84,.95}){
  double x=u*a.edge*ca;if(x>lo && x<hi)sample(x);
  x=d+u*b.edge*cb;if(x>lo && x<hi)sample(x);
 }
 return best>0;
}
static void rim_pair(World& w,Car& a,int i,const RoundedDisc& A,Car& b,int j,const RoundedDisc& B){
 RoundedDisc ma=A,mb=B;ma.edge=.5*(i<2?.241:.292);mb.edge=.5*(j<2?.241:.292);
 ma.radius*=.254/.356;mb.radius*=.254/.356;Touch t;
 if(!barrel_touch(ma,mb,t))return;
 auto phase=[](const Car& c,int k,const RoundedDisc& disc,V outward){
  V radial=unit(outward-disc.axis*dot(outward,disc.axis));
  V down=unit(-c.road.normal+disc.axis*dot(c.road.normal,disc.axis));
  return c.c[k].spin.angle+std::atan2(dot(disc.axis,cross(radial,down)),dot(radial,down));
 };
 double pa=phase(a,i,A,-t.normal),pb=phase(b,j,B,t.normal);
 double da=chord_deficit(ma.radius,a.c[i].rim_radial,pa-a.c[i].rim_phase);
 double db=chord_deficit(mb.radius,b.c[j].rim_radial,pb-b.c[j].rim_phase);
 t.depth-=da+db;if(t.depth<=0)return;
 // Both webs flex in series. First yield and hardening use the installed
 // rim's existing section model. A newly entering strip starts stress free.
 auto& contacts=w.tread_contacts;
 auto it=std::find_if(contacts.begin(),contacts.end(),[&](const TreadContact& p){
  return p.car_a==a.id && p.car_b==b.id && p.wheel_a==i && p.wheel_b==8+j;});
 if(it==contacts.end()){contacts.push_back({a.id,b.id,i,8+j,{},true});it=contacts.end()-1;}
 it->live=true;double h=w.clock.step;
 auto hit=it->region.apply(response(a,i,A,t.point),response(b,j,B,t.point),t.normal,t.depth,5.5e6/2,0,.22,h,
                            11000+2e6*.5*(da+db));
 it->force=hit.support.impulse/h;
 auto carry=[&](Car& c,int k,const RoundedDisc& disc,V impulse,double phase,double prior){
  auto& corner=c.c[k];hub_load(c,k,disc.axis,impulse/h);
  if(hit.yielded>0){
   double dent=prior+.5*hit.yielded;
   if(dent>corner.rim_radial){corner.rim_radial=dent;corner.rim_phase=phase;
    corner.rim_set=std::max(corner.rim_set,dent);if(dent>.004)corner.burst=true;}
  }
  c.heat+=.5*hit.support.heat;c.shell_elastic+=.5*hit.support.elastic;
 };
 carry(a,i,A,hit.impulse,pa,da);carry(b,j,B,-hit.impulse,pb,db);
 if(hit.support.impulse>0){a.struck=b.struck=true;w.report(a,b.id,t.point,{hit.closing,hit.support.impulse});}
}
void World::wheel_pairs(Car& a,Car& b){
 RoundedDisc A[4],B[4];
 for(int i=0;i<4;i++){A[i]=shape(a,i);B[i]=shape(b,i);}
 for(int i=0;i<4;i++){
  if(a.setup->s.wheel_mass[i]>0)wheel_door(*this,a,i,A[i],b);
  if(b.setup->s.wheel_mass[i]>0)wheel_door(*this,b,i,B[i],a);
 }
 for(int i=0;i<4;i++)for(int j=0;j<4;j++){
  if(a.setup->s.wheel_mass[i]<=0 || b.setup->s.wheel_mass[j]<=0)continue;
  Touch t;if(!shoulder_touch(A[i],B[j],t))continue;
  rim_pair(*this,a,i,A[i],b,j,B[j]);
  double k=1/(1/radial_rate(a,i)+1/radial_rate(b,j));
  auto patch=std::find_if(tread_contacts.begin(),tread_contacts.end(),[&](const TreadContact& p){
   return p.car_a==a.id && p.car_b==b.id && p.wheel_a==i && p.wheel_b==j;
  });
  if(patch==tread_contacts.end()){
   tread_contacts.push_back({a.id,b.id,i,j,{},true});patch=tread_contacts.end()-1;
  }
  patch->live=true;
  auto hit=patch->region.apply(response(a,i,A[i],t.point),response(b,j,B[j],t.point),t.normal,t.depth,k,325,.70,clock.step);
  patch->force=hit.support.impulse/clock.step;
  hub_load(a,i,A[i].axis,hit.impulse/clock.step);hub_load(b,j,B[j].axis,hit.impulse/(-clock.step));
  a.heat+=.5*hit.support.heat;b.heat+=.5*hit.support.heat;
  a.shell_elastic+=.5*hit.support.elastic;b.shell_elastic+=.5*hit.support.elastic;
  if(hit.closing>.15 && hit.support.impulse>0){
   b.struck=true;report(a,b.id,t.point,{hit.closing,hit.support.impulse});
  }
 }
}
static void beam_rim(World& w,Car& c,int i,const Road& r,V n,const BeamLoads& loads){
 auto& t=c.c[i];auto& spec=c.setup->s;if(spec.wheel_mass[i]<=0)return;
 // A separated bounding sphere rules out contact with either lip or the beam face.
 const V base=r.face(r.y).base;
 double distance=dot(c.hub(i)-base,n),radius=spec.tyre_radius[i],half=.5*spec.tyre_width[i];
 // At grazing incidence a rotating lip sector sweeps across a ridge faster than the
 // casing closes. Begin resolving that phase before the outer shoulder touches.
 bool detailed=spec.link_tube[20*i]>0;
 if(detailed && std::abs(distance)<half+radius+.10+std::abs(dot(n,t.b.v))*.012 && !t.detached){
  // A parked wheel beside the rail must not refine the whole grid. Bound the
  // swept disc over the refinement window, including hub motion and rotation.
  constexpr double horizon=.060;
  auto disc=shape(c,i);
  const auto& carrier=t.flex?t.loose:t.b;
  double axial=std::min(1.,std::abs(dot(disc.axis,n)));
  double extent=std::max(half,.5*(i<2?.241:.292))*axial+radius*std::sqrt(1-axial*axial);
  const V hub=carrier.velocity(disc.centre-carrier.p);
  // Only the way towards the rail and a tilt of the disc bring its rim nearer; its spin and the way along the rail do not. A hard blow may add 20 g.
  double nearer=horizon*(std::max(0.,-dot(n,hub))+std::sqrt(radius*radius+half*half)*norm(carrier.w-disc.axis*dot(carrier.w,disc.axis)))+10*G*horizon*horizon;
  if(distance<=extent+nearer)c.impact_window=std::max(c.impact_window,horizon);
 }
 if(distance>0 && distance*distance>radius*radius+half*half){
  t.casing_stroke=t.metal_stroke={};return;}
 auto s=shape(c,i);if(s.radius<=0)return;
 double reach=std::hypot(std::max(s.radius,spec.tyre_radius[i]*(.254/.356)),s.edge);
 // The rail lies behind the plane of its front: a disc that is wholly before that plane touches nothing.
 const double lean=std::min(1.,std::abs(dot(s.axis,n))),wide=std::max({s.edge,.46*spec.tyre_width[i],.146}),high=std::max(s.radius,spec.tyre_radius[i]*(.254/.356));
 if(dot(s.centre-base,n)>wide*lean+high*std::sqrt(1-lean*lean)+1e-9){t.casing_stroke=t.metal_stroke={};return;}
 double floor=r.p.y+dot(s.centre-r.p,r.ahead)*r.slope;
 if(r.bank!=0){int surf;floor=terrain(r,s.centre,surf,false);}
 if(s.centre.y+reach<floor+.30 || s.centre.y-reach>floor+.97){t.casing_stroke=t.metal_stroke={};return;}
 auto casing=strip_touch(s.centre,s.axis,s.radius,s.edge,base,n,floor+.30,floor+.97);
 auto flange=strip_touch(s.centre,s.axis,spec.tyre_radius[i]*(.254/.356),.46*spec.tyre_width[i],base,n,floor+.30,floor+.97);
 // A clipped support point on the beam face still has the face normal.
 // The oblique edge normal applies outside the vertical extent of the face.
 auto face=[&](StripTouch& hit,double radius,double width){
  V lip=s.centre-s.axis*std::copysign(width,dot(s.axis,n)),p;
  if(rim_support(lip,s.axis,radius,-n,floor+.30,floor+.97,p))
   hit={p,n,dot(p-base,n)};
 };
 face(casing,s.radius,s.edge);face(flange,radius*(.254/.356),.5*(i<2?.241:.292));
 V soft=casing.point,hard=flange.point;double tyre=-casing.gap,metal=-flange.gap;
 if(std::max(tyre,metal)<=0){t.casing_stroke=t.metal_stroke={};return;}
 V leading=tyre>=metal?soft:hard;
 double x;int station=w.track->rail_span(r,leading,x);
 int key=station*2+(r.y>0);
 auto post=std::find_if(w.posts.begin(),w.posts.end(),[&](const RailPost& p){return p.id==key;});
 if(post==w.posts.end()){w.posts.push_back({key,{}});post=w.posts.end()-1;}
 if(post->broken()){t.casing_stroke=t.metal_stroke={};return;}
 // Nor does one that is wholly behind the metal, on the other side of the rail: it came through a gap or over the top. One that still presses on the front does not get there.
 if(t.casing_stroke.depth<=0 && t.metal_stroke.depth<=0 && dot(s.centre-base,n)+wide*lean+high*std::sqrt(1-lean*lean)<-.08-post->section.set){t.casing_stroke=t.metal_stroke={};return;}
 int spans=2*int(w.track->stations.size());
 double deflection=0;for(auto& load:loads)deflection+=load.displacement(key,x,spans);
 auto rail=rail_law(x,1);double beam_rate=rail.unload;
 CrushLaw rim{2e6,.020,.70e6,.075,5e6,5.5e6,11000};
 double old=post->section.set,h=w.clock.step;
 double prior=t.casing_stroke.depth;
 // Rotation about the axle changes which material touches a ridge. The
 // axisymmetric envelope itself advances with the carrier and its tilt.
 const Body& carrier=t.flex||t.detached?t.loose:t.b;
 V at_hub=carrier.velocity(s.centre-carrier.p),tilt=carrier.w-s.axis*dot(carrier.w,s.axis);
 auto approach=[&](V p,V normal){return -dot(at_hub+cross(tilt,p-s.centre),normal);};
 double vs=tyre>0?approach(soft,casing.normal):0;
 double vm=metal>0?approach(hard,flange.normal):0;
 tyre=t.casing_stroke.approach(tyre-deflection-old,vs,h)+old;
 metal=t.metal_stroke.approach(metal-deflection-old,vm,h)+old;
 // Local lip strips pass through the patch as the rim rotates; only the
 // loaded arc folds. The barrel and spokes dish elastically in series.
 constexpr int N=Corner::sectors;double gap[N];V points[N],lever[N];
 static const auto circle=[](){std::array<V,N> seq{};
  for(int j=0;j<N;j++)seq[j]={0,std::cos(2*pi*j/N),std::sin(2*pi*j/N)};
  return seq;}();
 double R=radius*(.254/.356),width=.5*(i<2?.241:.292);
 M wheel=basis(c.orient(i));double phase=t.detached?0:t.spin.angle;
 V up=wheel.y*std::cos(phase)+wheel.z*std::sin(phase),ahead=cross(wheel.x,up);
 V centre=s.centre-wheel.x*std::copysign(width,dot(wheel.x,flange.normal));
 for(int j=0;j<N;j++){
  V p=centre+(up*circle[j].y+ahead*circle[j].z)*R;
  points[j]=p-s.centre;V arm=cross(points[j],flange.normal)/R;
  lever[j]={0,dot(arm,wheel.y),dot(arm,wheel.z)};
  gap[j]=metal-dot(p-hard,flange.normal)-rail_recess(p.y-floor);
 }
 // Estimated J flange: 5 mm section, 17 mm free height, 250 MPa yield.
 // After local yield the lip folds against the barrel over its free height.
 double arc=2*pi*R/N;
 CrushLaw strip={rim.initial/.12,.005,rim.rise/.12,.017,69e9*.005/.030,
                 cantilever_rate(69e9,std::pow(.005,3)/12,.017),250e6*.005*.005/(4*.017)};
 // Ten bending spokes, effective rectangular section from the straight web
 // rate, Z_el=b*t²/6 and Z_pl=b*t²/4. The dished centre provides the stroke.
 double span=R-.056,rib_rate=rim.unload/10,breadth=.035;
 double thick=span*std::cbrt(4*rib_rate/(69e9*breadth));
 double first=250e6*breadth*thick*thick/(6*span);
 double transition=thick*.5,stroke=.31*2*width;
 CrushLaw spoke{.5*first/transition,transition,.015*rib_rate,stroke,5*rim.unload,rib_rate,first};
 static const auto roots=[](){std::array<V,10> seq{};
  for(int j=0;j<10;j++)seq[j]={0,std::cos(2*pi*j/10),std::sin(2*pi*j/10)};
  return seq;}();
 V arms[10];for(int j=0;j<10;j++){V r=up*roots[j].y+ahead*roots[j].z;
  V arm=cross(r,wheel.x)*std::copysign(1.,dot(wheel.x,flange.normal));
  arms[j]={0,dot(arm,wheel.y),dot(arm,wheel.z)};}
 // Bearing centre to the disc bell. The hollow steel stub tilts under rim moment.
 constexpr double second=pi*(.027*.027*.027*.027-.016*.016*.016*.016)/4;
 double shaft_tilt=R*R*std::max(0.,.9505+spec.wheel_offset[i]-.915)/(205e9*second);
 // The opposed ball rows and the two arms of the alloy carrier also rotate under that couple.
 static const double race=race_tilt_rate(14,.0365,.017,35*rad,.007,113e9,8000);
 double carrier_I=(i<2?.60:.66)*.12*.07*.07*.07/12;
 shaft_tilt+=R*R*(1/race+.36/(12*71e9*carrier_I));
 auto local=annular_contact<N,10>(tyre,radial_rate(c,i),strip.portion(arc),gap,t.lip_set,points,lever,
                            rim.unload,rail,old,&spoke,t.spoke_set,arms,detailed?shaft_tilt:0);
 BackedResponse load{local.soft,local.hard,0,local.base_set,local.elastic};
 if(local.hard>0)hard=s.centre+local.centroid;
 t.casing_stroke.yield(load.base_set-old);t.metal_stroke.yield(load.base_set-old);
 double sum=load.soft+load.hard;if(sum<=0)return;
 // The reinforced bead enters the load path ahead of the flange.
 if(load.hard>0 || (load.soft>0 && prior>0 && metal>old-.010)){
  c.impact_window=.02;
 }
 double speed=(load.soft*vs+load.hard*vm)/sum;
 double ks=load.soft>0?radial_rate(c,i):0;
 double vh=load.hard>0?-dot(response(c,i,s,hard).velocity(),flange.normal):0;
 double support_speed=(ks*vs+local.metal_rate*vh)/(ks+local.metal_rate+rail.tangent(load.base_set,old));
 double force=foundation_force(sum,support_speed,2*std::sqrt(beam_rate*rail_modal_mass(1)),rail.onset);
 if(force<=0)return;
 post->section.set=load.base_set;
 post->stretch(x,deflection+load.base_set+sum/beam_rate,sum,loads,spans);
 double dt=h*force/sum;
 // Use the loaded arc of the flange and shoulder instead of applying the full
 // side force to the first touching vertex when the disc is almost parallel.
 if(load.soft>0 && std::abs(dot(casing.normal,s.axis))>.5)
  soft=lip_centroid(s.centre,s.axis,s.radius,s.edge,casing.normal,soft,
                    load.soft/radial_rate(c,i),floor+.30,floor+.97);
 auto a=fixed_surface(response(c,i,s,soft),casing.normal,load.soft*dt,.52*load.soft*dt);
 auto b=fixed_surface(response(c,i,s,hard),flange.normal,load.hard*dt,.22*load.hard*dt);
 if(t.balance.active){
  t.balance.loaded=true;
  t.balance.force+=(a.impulse+b.impulse)/h;
  t.balance.moment+=(cross(soft-s.centre,a.impulse)+cross(hard-s.centre,b.impulse))/h;
 }else hub_load(c,i,s.axis,(a.impulse+b.impulse)/h);
 V point=(soft*load.soft+hard*load.hard)/sum;
 double work=local.work;
 std::copy_n(local.support_set.begin(),10,t.spoke_set);
 V free=free_disc<10>(t.spoke_set,roots);
 for(int j=0;j<N;j++){
  double set=local.set[j];load.set=std::max(load.set,set+free.x+dot(circle[j],free));
  if(set<=t.lip_set[j])continue;
  t.lip_set[j]=set;
  V radial=up*circle[j].y+ahead*circle[j].z;
  double dent=set*std::max(0.,-dot(radial,flange.normal));
  if(dent>t.rim_radial){
   V down=unit(-r.normal+s.axis*dot(r.normal,s.axis));t.rim_radial=dent;
   t.rim_phase=t.spin.angle+std::atan2(dot(s.axis,cross(radial,down)),dot(radial,down));}
 }
 // A folded outer lip can still hold a seated bead. A radial dent deeper
 // than the safety hump opens a path past the bead.
 t.rim_set=std::max(t.rim_set,load.set);if(t.rim_radial>.004)t.burst=true;
 c.heat+=a.heat+b.heat+work;c.rail_work+=a.normal_work+b.normal_work-work;c.rail_elastic+=load.elastic;
 w.report(c,-1,point,{speed,force*h});
}
void World::wheel_beam(Car& c,V n,const BeamLoads& loads){
 for(int i=0;i<4;i++)if(!c.c[i].detached)beam_rim(*this,c,i,c.road,n,loads);
}
void World::free_beams(Car& c){
 for(int i=0;i<4;i++)if(c.loose_wheels&(1u<<i)){
  auto& t=c.c[i];
  Road r=track->project(t.loose.p,t.loose_seeded?t.loose_station:c.road.s);
  t.loose_station=r.s;t.loose_seeded=true;
  double radius=c.setup->s.tyre_radius[i],width=.5*c.setup->s.tyre_width[i];
  auto face=r.face(r.y);V inward=face.inward;double away=dot(t.loose.p-face.base,inward);
  V edge=t.loose.p-inward*away;edge.y=r.p.y;
  double travel=dot(t.free_previous-t.loose.p,inward);
  if(std::abs(away)>radius+width+.08+std::abs(travel)+.75)continue;
  int surf;double ground=terrain(r,edge,surf,false),x;
  int key=2*track->rail_span(r,edge,x)+(r.y>0);
  bool gone=false;
  for(const auto& post:posts)if(post.id==key){gone=post.broken();edge=edge-inward*post.section.set;break;}
  if(gone)continue;
  Body beam;beam.set_mass(0,{});beam.R=face.frame();beam.p=edge-inward*.04;beam.p.y=ground+.635;
  RoundedDisc disc{t.loose.p,t.loose.R.x,radius,width};Touch hit;
  Box band{{},{.04,.335,1+radius}};
  if(!cylinder_box(disc,band,beam,hit)){
   // A centre crossing both faces in one step meets the entry face.
   double now=dot(t.loose.p-beam.p,inward),before=now+travel;
   if(now*before>=0 || std::abs(travel)<.08)continue;
   double u=before/travel;disc.centre=t.free_previous+(t.loose.p-t.free_previous)*u;
   if(!cylinder_box(disc,band,beam,hit))continue;
   t.loose.p=disc.centre;hit.normal=inward*std::copysign(1.,before);
  }
  Ledger loss;const auto blow=impact(t.loose,beam,hit.point,hit.normal,.12,.35,loss);
  // Off, but jammed between its arch and the rail: the rail pushes the car through it, as fast as the car comes.
  if(blow.impulse>0 && !t.left_parent && std::any_of(t.arch_stroke,t.arch_stroke+4,[](const ContactRegion& a){return a.stored>0;}))
   report(c,-1,hit.point,{-dot(c.body.velocity(hit.point-c.body.p),hit.normal),blow.impulse});
  separate(t.loose,beam,hit.normal,hit.depth);c.heat+=loss.heat;c.rail_work+=loss.deformation;
 }
}
extern "C" int world_scrapes(const World* w,double* out,int cap){
 if(!w||cap<0||(!out && cap))return -1;
 int rows=0;for(const auto& c:w->cars)if(c.active)for(int i=0;i<8 && rows<cap;i++){
  const auto& sample=c.scrapes[i];if(sample.load<=0)continue;
  double* row=out+7*rows++;row[0]=c.id;row[1]=i;put(row+2,sample.point);
  row[5]=sample.slip;row[6]=sample.load;
 }
 return rows;
}
