#include <iterator>
#include <mutex>
#include <utility>
#include "internal.hpp"
#include <limits>
#include <new>
static_assert(sizeof(Event)==7*sizeof(double));
bool valid_spec(const double* p){
 if(!p)return false;
 for(std::size_t i=0;i<sizeof(Spec)/sizeof(double);i++)if(!std::isfinite(p[i]))return false;
 Spec s;std::memcpy(&s,p,sizeof s);
 for(int k=0;k<3;k++)if(s.hull[k+3]<s.hull[k])return false;
 if(s.mass[0]<=0 || s.driver_mass[0]<0 || s.fuel[0]<0 || s.gears[0]<1 || s.gears[0]>7)return false;
 for(int i=0;i<4;i++)if(s.mount_rate[i]<0 || s.upright_mass[i]<=0 || s.wheel_mass[i]<0 || s.tyre_radius[i]<0 ||
  s.upright_inertia[3*i]<=0 || s.upright_inertia[3*i+1]<=0 || s.upright_inertia[3*i+2]<=0)return false;
 return s.inertia[0]>0 && s.inertia[1]>0 && s.inertia[2]>0;
}
static std::shared_ptr<const Build> build(const World& world,const double* p){
 // Identical setups share geometry and material tables. All evolving state belongs to Car.
 Spec s;std::memcpy(&s,p,sizeof s);Build::compile_gears(s);
 for(auto& car:world.cars)if(std::memcmp(&car.setup->s,&s,sizeof s)==0)return car.setup;
 return std::make_shared<Build>(s);
}
static Car* get(World* w,int id){return w && id>=0 && std::size_t(id)<w->cars.size() && w->cars[id].active?&w->cars[id]:nullptr;}
void Car::collect(ImpactGroup& g){
 // Metal links transmit the high-frequency common mode; the elastomer-mounted power unit has its own response.
 g.add(body);
 for(int i=0;i<4;i++){bool attached=false;
  for(int j=0;j<5;j++)attached|=alive(*this,J_link_in+5*i+j)&&alive(*this,J_link_out+5*i+j);
  if(attached){g.add(c[i].b);if(c[i].flex)g.add(c[i].loose);}}
 g.collect();
}
// Face normal points into the structure. Local faces: left/right, roof/floor, nose/tail.
static constexpr V inward[]={{-1,0,0},{1,0,0},{0,-1,0},{0,1,0},{0,0,-1},{0,0,1}};
static int face_of(const Car& c,V normal){
 V n=transpose(c.body.R)*normal;int face=0;
 for(int i=1;i<6;i++)if(dot(n,inward[i])>dot(n,inward[face]))face=i;
 return face;
}
static int zone_of(const Car& c,V point){
 V local=transpose(c.body.R)*(point-c.body.p)-c.hull().centre;
 return (local.z<0?2:0)+(local.x<0?1:0)+(local.y>0?4:0);
}
static CrushLaw structure(const Car& c,int face){
 auto& s=c.setup->s;
 if(face==4)return {2.6e6,.08,1.17e6,std::max(.14,.80*(s.hull[5]-s.wheel_pos[2])),10e6,28e6};
 if(face==5)return {3.1e6,.07,1.6e6,std::max(.14,.68*(s.wheel_pos[8]-s.hull[2])),12e6,30e6};
 if(face<2)return {3.6e6,.055,2.1e6,std::max(.10,.48*(s.hull[3]-s.hull[0])-.68),14e6,32e6};
 return {2.e6,.045,1.3e6,.24*(s.hull[4]-s.hull[1]),9e6,22e6};
}
static void radiator_strike(Car& c,int face,int zone,double set,double share){
 if(face==4 && !(zone&2)){
  // Front exchanger at z=2.12, depth 55 mm. A crushed channel opens at
  // the exposed end tank. The sound side still supports the other half.
  double gap=std::max(0.,c.setup->s.hull[5]-2.1475);
  c.core_opening=std::max(c.core_opening,.00032*clip((set-gap)/.055,0.,1.)*share);
 }
}
static void deform(Car& c,int face,int zone,const CrushLaw& material,double set,double share=1){
 double& old=c.plastic[face][zone];if(set<=old)return;
 c.dented=true;c.dent[zone]+=inward[face]*(set-old);
 c.crush[zone]+=share*(material.work_at(set)-material.work_at(old));old=set;
 radiator_strike(c,face,zone,set,share);c.residual[zone]=norm(c.dent[zone]);c.damage[zone]=std::max(c.damage[zone],std::min(1.,set/material.stroke));

}
void World::report(Car& c,int other,V point,Impact hit){
 // While both hold each other and while they spring back they push as well. Only an approach counts as a blow to the car (`struck`).
 if(hit.closing>.15)c.struck=true;
 Event e{{double(c.id),double(other),std::max(0.,hit.closing),hit.impulse,point.x,point.y,point.z}};
 // One row for each two that meet, however many points and steps their contact has: the impulses add up, the place is that of the fastest approach.
 for(int k=0;k<count;k++)if(auto& d=events[(first+k)%events.size()].data;d[0]==e.data[0] && d[1]==e.data[1]){
  const double impulse=d[3]+hit.impulse;if(hit.closing>d[2])for(int j=0;j<7;j++)d[j]=e.data[j];d[3]=impulse;return;}
 if(count==int(events.size())){first=(first+1)%events.size();count--;}
 events[(first+count++)%events.size()]=e;
}
// The two crash boxes share a .14 m high load path centred .32 m above design ground.
static Box beam_band(const Car& c){
 Box b=c.hull();double y=clip(.32-c.cg.y,b.centre.y-b.half.y,b.centre.y+b.half.y);
 b.half.y=std::min(.07,b.half.y-std::abs(y-b.centre.y));b.centre.y=y;
 return b;
}
static Footprint supported(Box box,const Car& a,Box incident,const Car& b,V out,int face,int zone){
 auto f=footprint(box,a.body,incident,b.body,out,face);
 double total=0;for(double x:f.area)total+=x;if(!total){f.area[zone]=1;f.coverage=1;}
 return f;
}
static void panel_set(Car& c,int face,const Footprint& path,const Footprint& backing,
                      const CrushLaw& law,double prior,double set){
 if(set<=prior)return;
 c.dented=true;double work=law.work_at(set)-law.work_at(prior);
 // Once the box folds to its backing plate, the surrounding structure shares the load.
 double spread=clip((.5*(prior+set)-(face==4?.20:.30))/.24,0.,1.);
 for(int i=0;i<8;i++){
  double share=path.area[i]*(1-spread)+backing.area[i]*spread;if(share<=1e-12)continue;
  double& local=c.plastic[face][i];double increment=std::min(set-prior,std::max(0.,set-local));
  radiator_strike(c,face,i,set,share);c.dent[i]+=inward[face]*increment;local+=increment;c.residual[i]=norm(c.dent[i]);
  c.damage[i]=std::max(c.damage[i],std::min(1.,set/law.stroke));c.crush[i]+=work*share;
 }
}
void World::pair_hit(Car& c,Car& other,V normal,double depth){
 V point{};
 auto it=std::find_if(patches.begin(),patches.end(),[&](const CollisionPatch& p){return p.a==c.id && p.b==other.id;});
 double h=clock.step;
 bool first_contact=it==patches.end();
 if(first_contact){
  int fa=face_of(c,normal),fb=face_of(other,-normal);
  Box a=c.hull(),b=other.hull(),pa=a,pb=b;
  point=face_contact(a,c.body,b,other.body,normal);
  bool longitudinal=fa>=4 && fb>=4;
  if(longitudinal){
   Box ba=beam_band(c),bb=beam_band(other);V axis;double pen;
   if(overlap(ba,c.body,bb,other.body,axis,pen) && std::abs(dot(axis,normal))>.85){
    pa=ba;pb=bb;normal=axis;depth=pen;point=face_contact(pa,c.body,pb,other.body,normal);
   }else if(std::abs(dot(c.body.R.y,other.body.R.y))>.95){
    // If the beams pass above one another the fascia can deflect to a recessed hard face.
    auto recess=[](Box box,int face){
     double half_skin=std::min(.015,box.half.z);
     box.centre.z+=face==4?-half_skin:half_skin;box.half.z-=half_skin;return box;};
    pa=recess(a,fa);pb=recess(b,fb);
    if(!overlap(pa,c.body,pb,other.body,axis,pen))return;
    normal=axis;depth=pen;point=face_contact(pa,c.body,pb,other.body,axis);
    fa=face_of(c,normal);fb=face_of(other,-normal);
   }
  }else if((fa>=4 && fb<2) || (fb>=4 && fa<2)){
   // In a T-bone the striking end beam loads the opposite door or sill
   // where it actually crosses the flank, including when the body rolls.
   Box ea=fa>=4?beam_band(c):a,eb=fb>=4?beam_band(other):b;V n;double pen;
   if(overlap(ea,c.body,eb,other.body,n,pen) && dot(n,normal)>.85){
    pa=ea;pb=eb;normal=n;depth=pen;point=face_contact(pa,c.body,pb,other.body,n);
   }
  }
  int za=zone_of(c,point),zb=zone_of(other,point);
  CollisionPatch p{c.id,other.id,fa,fb,true,transpose(c.body.R)*normal,
    transpose(c.body.R)*(point-c.body.p),transpose(other.body.R)*(point-other.body.p),
    depth,0,0,{},{}};
  p.primary[0]=supported(a,c,pb,other,-normal,fa,za);p.primary[1]=supported(b,other,pa,c,normal,fb,zb);
  p.backing[0]=supported(a,c,b,other,-normal,fa,za);p.backing[1]=supported(b,other,a,c,normal,fb,zb);
  for(int i=0;i<8;i++){
   p.pa+=p.primary[0].area[i]*c.plastic[fa][i];p.pb+=p.primary[1].area[i]*other.plastic[fb][i];}
  patches.push_back(p);
  it=patches.end()-1;
 }
 auto& patch=*it;patch.live=true;
 normal=c.body.R*patch.axis;
 point=(c.body.point(patch.arm_a)+other.body.point(patch.arm_b))*.5;
 if(patch.fa<2 && patch.fb<2){
  // Sliding flanks load the material currently opposite them. A contact
  // attached to the first material points can remain metres behind the load.
  V na=c.body.R*inward[patch.fa],nb=other.body.R*(-inward[patch.fb]);
  if(dot(na,nb)>.9){normal=unit(na+nb);point=face_contact(c.hull(),c.body,other.hull(),other.body,normal);}
 }
 ImpactGroup a,b;c.collect(a);other.collect(b);auto& x=a.combined;auto& y=b.combined;
 V ra=point-x.p,rb=point-y.p,relative=x.velocity(ra)-y.velocity(rb);
 auto A=structure(c,patch.fa),B=structure(other,patch.fb);
 // In an end-on collision only columns behind the overlapping projected area engage.
 if(patch.fa>=4 && patch.fb>=4){A=A.portion(patch.backing[0].coverage);B=B.portion(patch.backing[1].coverage);}
 double vn=dot(relative,normal);
 // The normal stroke is conjugate to the velocity at the force application point.
 // Initial overlap can include pre-existing interpenetration at spawn. Only incoming motion does work.
 if(first_contact)patch.depth=vn<0?std::min(patch.depth,-h*vn)+h*vn:0;
 auto compression=compress_pair(patch.depth-.5*h*vn,A,patch.pa,B,patch.pb);
 patch.force=compression.force;double j=compression.force*h;
 if(j<=0){patch.depth-=h*vn;return;}
 V tang=relative-normal*vn,dir=unit(tang);
 double lateral=std::min(.45*j,norm(tang)/std::max(1e-9,mobility(x,ra,dir)+mobility(y,rb,dir)));
 V friction=dir*(-lateral),J=normal*j+friction;
 x.at(J,ra);y.at(-J,rb);
 V mean=(relative+x.velocity(ra)-y.velocity(rb))*.5;
 patch.depth-=h*dot(mean,normal);
 compression=compress_pair(patch.depth,A,patch.pa,B,patch.pb);
 double heat=-dot(friction,mean);
 a.distribute();b.distribute();c.heat+=.5*heat;other.heat+=.5*heat;
 c.shell_elastic+=compression.elastic_a;other.shell_elastic+=compression.elastic_b;
 if(patch.fa<2 && patch.fb<2 && (compression.set_a>patch.pa || compression.set_b>patch.pb)){
  patch.primary[0]=supported(c.hull(),c,other.hull(),other,-normal,patch.fa,zone_of(c,point));
  patch.primary[1]=supported(other.hull(),other,c.hull(),c,normal,patch.fb,zone_of(other,point));
  patch.backing[0]=patch.primary[0];patch.backing[1]=patch.primary[1];
 }
 panel_set(c,patch.fa,patch.primary[0],patch.backing[0],A,patch.pa,compression.set_a);
 panel_set(other,patch.fb,patch.primary[1],patch.backing[1],B,patch.pb,compression.set_b);
 patch.pa=compression.set_a;patch.pb=compression.set_b;
 c.struck=other.struck=true;
 report(c,other.id,point,{-vn,j});
}
void World::floor_hit(Car& c,int corner,V point,V normal,double depth,bool beam_edge){
 Body& b=c.body;V arm=point-b.p,velocity=b.velocity(arm);
 double closing=-dot(velocity,normal),h=clock.step,inv=mobility(b,arm,normal);
 // A scuff should load the shell through its velocity. Moving its pose alone stretches every mount.
 int face=face_of(c,normal);auto law=structure(c,face);double prior=c.plastic[face][corner];
 double projection=std::max(.5,dot(normal,b.R*inward[face])),k=4.8e6;
 double set=law.compress_set(prior+depth/projection,prior,k*projection*projection);
 auto contact=compliant_support(std::max(0.,depth-(set-prior)*projection),closing,k,16000,inv,h);
 if(contact.impulse<=0)return;
 V tang=velocity+normal*closing,dir=unit(tang);
 V friction=dir*(-std::min((beam_edge?.22:.57)*contact.impulse,norm(tang)/std::max(1e-9,mobility(b,arm,dir))));
 b.at(normal*contact.impulse+friction,arm);
 V mean=(velocity+b.velocity(arm))*.5;
 double slip=norm(mean-normal*dot(mean,normal)),load=contact.impulse/h;
 auto& sample=c.scrapes[corner];
 if(!beam_edge && (!sample.load || slip*load>=sample.slip*sample.load))sample={point,slip,load};
 c.heat+=std::max(0.,-dot(friction,mean))+contact.heat;
 if(beam_edge){
  c.edge_stroke.yield((set-prior)*projection);
  double fold=law.work_at(set)-law.work_at(prior);
  c.rail_work-=contact.impulse*dot(normal,mean)+fold+contact.heat;
  c.rail_elastic+=contact.elastic;
 }else c.shell_elastic+=contact.elastic;
 deform(c,face,corner,law,set);
 if(!beam_edge && !(c.floor_mask&(1u<<corner)))c.struck=true;      // the ground carries a car that lies on it: named only when it lands
 if(closing>.15 || beam_edge || !(c.floor_mask&(1u<<corner)))report(c,beam_edge?-1:-2,point,{closing,contact.impulse});
}
BeamLoad World::beam(Car& c,V p,V n,double depth,int key,int bay,const BeamLoads& previous){
 auto it=std::find_if(posts.begin(),posts.end(),[key](const RailPost& r){return r.id==key;});
 if(it==posts.end()){posts.push_back({key,{}});it=posts.end()-1;}
 // A deformable rail loads the sprung shell over many steps. The links
 // transmit that pulse to each upright at their actual hard points.
 auto& b=c.body;
 V arm=p-b.p,velocity=b.velocity(arm);double vn=dot(velocity,n),h=clock.step;
 double t;track->rail_span(c.road,p,t);
 if(it->broken()){c.rail_stroke[bay]={};return {};}
 auto post=rail_law(t,2);double rate=post.unload;
 int face=face_of(c,n),zone=zone_of(c,p);auto skin=structure(c,face);
 // The outer laminate first folds against the post. Normal resistance
 // rises steeply once the inner crash housing or tub is reached.
 double z=dot(p-c.origin(),c.body.R.z);
 // Door intrusion member between its hinges (+.97 m) and striker (-.66 m).
 // The arch cheeks outside this interval fold back to the narrower tub.
 double door=clip(std::min(z+1.0,1.3-z)/.33,0.,1.);
 double half=.5*(c.setup->s.hull[3]-c.setup->s.hull[0]);
 double setback=face<2?std::max(.08,half-(.75+std::max(0.,.864*half-.75)*door)):
                 face==4?std::max(.12,c.setup->s.hull[5]-2.03):.16;
 if(face!=2 && face!=3)skin={.65e6,.055,.30e6,setback,skin.backing,10e6};
 // Rail section and facing structure carry the same normal force.
 double old=bay==2?c.door_set[face]:c.plastic[face][zone];
 int feature=face*8+zone;auto& stroke=c.rail_stroke[bay];
 if(c.rail_feature[bay]!=feature)stroke={};
 c.rail_feature[bay]=feature;c.rail_face=feature;
 int spans=2*int(track->stations.size());
 double nearby=0;for(auto& load:previous)nearby+=load.displacement(key,t,spans);
 depth-=nearby;
 double post_set=it->section.set;
 depth=stroke.approach(depth-old-post_set,-vn,h)+old+post_set;
 auto response=compress_pair(depth,skin,old,post,post_set);
 if(response.force<=0)return {};
 stroke.yield(response.set_a-old+response.set_b-post_set);
 it->section.set=response.set_b;
 it->stretch(t,nearby+response.set_b+response.force/rate,response.force,previous,spans);
 // Steel hysteresis is already in the folding laws. A point at first touch
 // has no contact area and cannot transmit an instantaneous viscous step.
 double ks=skin.tangent(response.set_a,old),kp=post.tangent(response.set_b,post_set);
 double force=foundation_force(response.force,-vn*ks/(ks+kp),2*std::sqrt(rate*rail_modal_mass(2)),post.onset);
 if(force<=0)return {};

 double j=force*h;
 V tang=velocity-n*vn;double speed=norm(tang);
 V friction=unit(tang)*(-std::min(.22*j,speed/std::max(1e-9,mobility(b,arm,unit(tang)))));
 b.at(n*j+friction,arm);V mean=(velocity+b.velocity(arm))*.5;
 c.rail_work+=-power(n*j,mean)-(skin.work_at(response.set_a)-skin.work_at(old));
 c.rail_elastic+=response.elastic_a;
 c.heat-=power(friction,mean);
 if(bay==2){
  c.door_set[face]=response.set_a;
  c.crush[zone]+=skin.work_at(response.set_a)-skin.work_at(old);
  if(response.set_a>0){c.dented=true;double d=dot(c.dent[zone],inward[face]);
   c.dent[zone]+=inward[face]*std::max(0.,response.set_a-d);
   c.residual[zone]=norm(c.dent[zone]);c.damage[zone]=std::max(c.damage[zone],std::min(1.,response.set_a/skin.stroke));}
 }else deform(c,face,zone,skin,response.set_a);
 report(c,-1,p,{-vn,j});
 return {key,t,force};
}
void World::contacts(Car& c){
 bool flat=track->stations.empty();auto& b=c.body;auto box=c.hull();const Road& r=c.road;
 V normal=flat?V{0,1,0}:r.normal;V bottom=support(box,b,-normal);int surf;
 bool rail=!flat && r.near_rail();
 // Every vertex of the shell is above its lowest support plane. Over [-2,3]
 // station intervals ground_rise bounds the piecewise-linear profile above that plane.
 double distance=dot(bottom-r.p,normal);
 double crest=r.ground_rise+(r.course?(r.kerb?.073:.037):std::abs(r.bend)>.0075?.048:.00135);
 // Behind the rail the ground is no strip of road: there every corner asks for its own height.
 const bool wild=r.wild && std::abs(r.y)+norm(box.half)>r.rail[r.y>0]+.7;
 bool ground=c.dented || wild || (flat?bottom.y<0:distance<=crest*normal.y);
 if(!ground && r.profile){
  V centre=b.point(box.centre)-r.p,along=transpose(b.R)*r.ahead;
  double span=std::abs(along.x)*box.half.x+std::abs(along.y)*box.half.y+std::abs(along.z)*box.half.z;
  ground=std::abs(dot(centre,r.ahead))+span>8*r.scale;
 }
 if(!rail && c.rail_face!=-1){for(auto& st:c.rail_stroke)st={};std::fill_n(c.rail_feature,3,-1);c.rail_face=-1;c.edge_stroke={};
  for(auto& t:c.c)if(!t.detached){t.casing_stroke={};t.metal_stroke={};}}
 if(!ground && !rail){c.floor_mask=0;return;}
 unsigned mask=0;
 if(ground)for(int i=0;i<8;i++){
  V corner={(i&1?-1.:1.)*box.half.x,(i&4?1.:-1.)*box.half.y,(i&2?-1.:1.)*box.half.z};
  V p=b.point(box.centre+corner)+b.R*c.dent[i];
  if(!r.profile && !wild && dot(p-r.p,normal)>(flat?0.:crest)*normal.y)continue;
  double height=terrain(r,p,surf,flat);
  if(p.y<height){
   V n=flat?normal:surface_normal(r,p);floor_hit(c,i,p,n,(height-p.y)*n.y);mask|=1u<<i;}
 }
 c.floor_mask=mask;if(!rail)return;
 double side=std::copysign(1.,r.y);auto face=r.face(side);V n=face.inward,contact{};
 // Support polygon: the outline of the body at rail height, with the outer edge of each flank.
 const double* belt=c.setup->s.outline;constexpr int points=sizeof(Spec::outline)/sizeof(double)/2,count=2*(points-1);
 if(dot(support(box,b,-n)-face.base,n)>0){
  c.rail_face=-2;for(auto& st:c.rail_stroke)st={};std::fill_n(c.rail_feature,3,-1);wheel_beam(c,n,{});return;}
 // A shell moving over or under the finite band can load its free edge.
 // At such a contact the separating normal is no longer the flank normal.
 // The band is set at the car's station; along the rail it extends past both ends of the shell.
 Body beam_body;beam_body.R=face.frame();beam_body.p=face.base-n*.04;beam_body.p.y+=.635;
 if(r.bank!=0)beam_body.p.y=terrain(r,beam_body.p,surf,false)+.635;
 // The roof can touch the upper edge only where the displaced sheet remains.
 double span_x=0,set=0;int band_key=2*track->rail_span(r,beam_body.p,span_x)+(side>0);bool edge_present=true;
 for(const auto& post:posts)if(post.id==band_key){edge_present=!post.broken();set=post.section.set;beam_body.p=beam_body.p-n*set;break;}
 // Wholly on the other side of the rail nothing touches it any more, unless it still presses on the front.
 if(c.edge_stroke.depth<=0 && std::none_of(c.rail_stroke,c.rail_stroke+3,[](const ContactStroke& a){return a.depth>0;}) && dot(support(box,b,n)-face.base,n)<-.08-set){c.edge_stroke={};c.rail_face=-2;for(auto& st:c.rail_stroke)st={};std::fill_n(c.rail_feature,3,-1);wheel_beam(c,n,{});return;}
 Box band{{},{.04,.335,5}};V edge_normal;double edge_depth;
 if(edge_present && overlap(box,b,band,beam_body,edge_normal,edge_depth) && std::abs(edge_normal.y)>std::abs(dot(edge_normal,n))){
  V p=support_face(box,b,-edge_normal,beam_body.p);int zone=zone_of(c,p);
  V dent=b.R*c.dent[zone];p+=dent;
  double approach=-dot(b.velocity(p-b.p),edge_normal);
  // Deep in a side strike the shortest escape axis can become vertical.
  // Trace both overlaps back at their closing speeds. The last axis to enter
  // determines which surface was struck. A landing can still rest on the lip.
  V flank=support(box,b,-n);
  double side_depth=std::max(0.,dot(beam_body.p-flank,n)+band.half.x);
  double side_speed=-dot(b.velocity(flank-b.p),n);
  if(side_speed<=0 || side_depth*std::max(0.,approach)>=edge_depth*side_speed){
   double press=c.edge_stroke.approach(edge_depth-dot(dent,edge_normal),approach,clock.step);
   if(press>0)floor_hit(c,zone,p,edge_normal,press,true);
   c.rail_face=face_of(c,edge_normal)*8+zone;
   for(auto& st:c.rail_stroke)st={};
   std::fill_n(c.rail_feature,3,-1);wheel_beam(c,n,{});return;
  }
 }
 c.edge_stroke={};
 V ring[count][2];double above[count][2],past[count][2];      // `past`: how far a corner is beyond the front of the rail. The ground under it matters only where it, or the other end of an edge, is
 BeamLoads loads{};double total[3]{},penetration[3]{};V patch[3]{};
 bool flank=face_of(c,n)<2;
 auto consider=[&](V p,double height){
  double depth=-dot(p-face.base,n)-rail_recess(height);if(depth<=0)return;
  double z=dot(p-c.origin(),b.R.z);int bay=flank?(z>.97?0:z<-.66?1:2):0;
  patch[bay]+=p*depth;total[bay]+=depth;penetration[bay]=std::max(penetration[bay],depth);
 };
 auto edge=[&](V p,V q,double hp,double hq){
  if(std::max(hp,hq)<.30 || std::min(hp,hq)>.97)return;
  for(double level:{.30,.38,.455,.53,.61,.66,.74,.815,.89,.97})
   if((hp-level)*(hq-level)<0)consider(p+(q-p)*((level-hp)/(hq-hp)),level);};
 auto& spec=c.setup->s;
 for(int j=0;j<count;j++)for(int k=0;k<2;k++){
  int f=j<=count/2?j:count-j;const double x=belt[2*f]*(j<=count/2?1:-1),z=belt[2*f+1];
  V p=b.point(V{x,spec.hull[1+3*k],z}-c.cg);ring[j][k]=p;past[j][k]=-dot(p-face.base,n);
 }
 for(int j=0;j<count;j++){const int next=(j+1)%count,last=(j+count-1)%count;
  for(int k=0;k<2;k++)if(past[j][k]>0 || past[j][1-k]>0 || past[next][k]>0 || past[last][k]>0)above[j][k]=ring[j][k].y-terrain(r,ring[j][k],surf,false);
 }
 for(int j=0;j<count;j++)for(int k=0;k<2;k++)if(past[j][k]>0)consider(ring[j][k],above[j][k]);
 for(int j=0;j<count;j++){const int next=(j+1)%count;
  if(past[j][0]>0 || past[j][1]>0)edge(ring[j][0],ring[j][1],above[j][0],above[j][1]);
  for(int k=0;k<2;k++)if(past[j][k]>0 || past[next][k]>0)edge(ring[j][k],ring[next][k],above[j][k],above[next][k]);
 }
 c.rail_face=-2;
 for(int bay=0;bay<3;bay++){
  if(!total[bay]){c.rail_feature[bay]=-1;c.rail_stroke[bay]={};continue;}
  contact=patch[bay]/total[bay];double x;int station=track->rail_span(r,contact,x);
  loads[bay]=beam(c,contact,n,penetration[bay],station*2+(side>0),bay,loads);
 }
 wheel_beam(c,n,loads);
}
// Detached castings and panels use oriented boxes; the rail occupies only its metal band.
void World::loose_contacts(Car& owner){
 auto collide=[&](Body& piece,Box box,FreePath& path,bool rails,double radius=0.){
  double reach=norm(box.half);
  if(rails && !track->stations.empty()){
   Road r=track->project(piece.p,path.seeded?path.station:owner.road.s);path.station=r.s;path.seeded=true;
   auto face=r.face(r.y);V inward=face.inward;double away=dot(piece.p-face.base,inward);
   if(std::abs(away)<reach+.25){
    // The nearest point of the face to the piece.
    V edge=piece.p-inward*away;edge.y=r.p.y;
    int surface;double height=terrain(r,edge,surface,false);
    Body beam;beam.set_mass(0,{});beam.R=face.frame();
    // Outer envelope of both 80 mm corrugated sections.
    beam.p=edge-inward*.04;beam.p.y=height+.635;
    double x;int key=2*track->rail_span(r,edge,x)+(r.y>0);
    for(const auto& post:posts)if(post.id==key){if(post.broken()){beam.p.y-=10;break;}beam.p=beam.p-inward*post.section.set;break;}
    Box band{{},{.04,.335,reach+1}};V n;double depth;
    if(overlap(box,piece,band,beam,n,depth)){
     V point=support_face(box,piece,-n,piece.p);Ledger loss;
     if(&piece==&owner.motor){if(const auto hit=owner.engine_blow(1,beam,point,n,depth,clock.step);hit.impulse>0)report(owner,-1,point,hit);return;}
     impact(piece,beam,point,n,.12,.35,loss);separate(piece,beam,n,depth);      // through the crushed tail
     owner.heat+=loss.heat;owner.rail_work+=loss.deformation;
    }
   }
  }
  for(auto& car:cars)if(car.stepping){
   bool own=&car==&owner;if(own && &piece==&owner.motor && owner.held.any())continue;      // its own shell it meets part by part, see Car::hold_move()
   Box shell=car.hull();V delta=piece.p-car.body.point(shell.centre),n;double depth;
   double range=reach+norm(shell.half);
   if(dot(delta,delta)>range*range || !overlap(box,piece,shell,car.body,n,depth)){
    if(own)path.left_parent=true;
    continue;
   }
   if(own && !path.left_parent)continue; // born inside its own shell
   V point=support_face(box,piece,-n,car.body.point(shell.centre));
   if(radius>0){ // replace square radial support by the actual circular rim
    V axle=piece.R.x,radial=n-axle*dot(n,axle);
    V radial_point=piece.p-unit(radial)*radius;
    double side=dot(n,axle);point=radial_point;
    if(std::abs(side)>1e-6)point=point-axle*std::copysign(box.half.x,side);
    depth-=dot(point-support(box,piece,-n),n);if(depth<=0)continue;
   }
   ImpactGroup group;car.collect(group);Ledger loss;
   V before=car.body.v;
   Impact hit;if(&piece==&owner.motor){hit=owner.engine_blow(2,group.combined,point,n,depth,clock.step);group.distribute();}
   else{hit=impact(piece,group.combined,point,n,.12,.45,loss);group.distribute();
    const V centre=group.combined.p;separate(piece,group.combined,n,depth);
    for(int j=0;j<group.count;j++)group.members[j]->p+=group.combined.p-centre;}
   car.acceleration+=(car.body.v-before)/clock.step;car.heat+=loss.heat+loss.deformation;
   if(hit.closing>.15)car.struck=true;
  }
 };
 if(owner.motor.im && !owner.motor_supported())
  {owner.motor_on=0;collide(owner.motor,{{},{.28,.23,.32}},owner.motor_path,true);
   for(int on:{1,2})if(!(owner.motor_on&(1u<<on)))owner.heat+=owner.motor_touch[on].release();}
 if(owner.strewing)for(auto& p:owner.debris)collide(p.b,{{},p.half},p.path,!p.rests);
 for(int i=0;i<4;i++)if(owner.loose_wheels&(1u<<i)){
  auto& t=owner.c[i];auto& s=owner.setup->s;if(s.wheel_mass[i]<=0)continue;
  FreePath path{t.loose_station,t.loose_seeded,t.left_parent};double r=s.tyre_radius[i];
  collide(t.loose,{{},{.5*s.tyre_width[i],r,r}},path,false,r);t.left_parent=path.left_parent;
 }
}
// Convected fields change on the body-length crossing time. Sample at 100 Hz.
void World::air_field(){
 if(cars.size()>1)for(auto& b:cars)if(b.active){
  double width=2*b.setup->hull.half.x;b.wake_area=b.drag_area();
  if(width>0)b.shed_phase=std::remainder(b.shed_phase+.01*(2*pi*.18)*norm(b.body.v)/width,2*pi);
 }
 for(auto& a:cars)if(a.active){
  a.wake=a.wake_front=a.wake_rear=a.buffet=a.side_stream=a.side_force=0;
  for(const auto& b:cars)if(&a!=&b && b.active){
   V delta=a.body.p-b.body.p;
   if(dot(delta,delta)>120*120 || std::abs(delta.y)>12)continue;
   double speed=norm(b.body.v);if(speed<2)continue;
   V axial=b.body.v/speed;
   if(dot(axial,a.body.R.z)<.6)continue;
   double x=dot(delta,b.body.R.x),down=-dot(delta,axial);
   double width=2*b.setup->hull.half.x,height=2*b.setup->hull.half.y;
   if(width<=0 || height<=0)continue;
   if(down>b.setup->hull.half.z){
    auto sample=[&](double z,double y){
     V d=delta+a.body.R.z*z;
     auto flow=momentum_wake(speed,b.wake_area,width,height,std::max(0.,-dot(d,axial)-b.setup->hull.half.z));
     return flow.deficit(dot(d,b.body.R.x),std::max(0.,dot(d,b.body.R.y)+y));};
    double entry=clip((down-b.setup->hull.half.z)/width,0.,1.);
    double centre=entry*sample(0,.55);
    if(centre>a.wake){
     a.wake=centre;a.wake_front=entry*sample(a.setup->hull.half.z,.22);a.wake_rear=entry*sample(-a.setup->hull.half.z,1.0);
     a.buffet=.24*centre*std::sin(b.shed_phase-2*pi*.18*down/width+b.id);
    }
   }
   if(std::abs(x)>width*.75 && std::abs(x)<2.5*width && std::abs(down)<2*b.setup->hull.half.z){
    double overlap=(1-std::abs(down)/(2*b.setup->hull.half.z))*std::max(0.,1-std::abs(dot(delta,b.body.R.y))/height);
    auto stream=dipole_flow(speed,.5*width,x,down);
    // Nose inlet sees the disturbance ahead of the low-pressure door gap.
    a.side_stream+=dipole_flow(speed,.5*width,x,down-a.setup->hull.half.z).z*overlap;
    a.side_force-=std::copysign(1.,x)*overlap*.45*1.2*stream.z*(speed+.5*stream.z);
   }
  }
 }
}
// Can these two touch within the next step? The bodies, and whatever has come off them.
bool World::near(const Car& a,const Car& b){
 constexpr double piece=1.2,margin=.3;                  // longest half diagonal of a loose part, and more than anything moves in a step
 auto each=[](const Car& c,auto&& f){
  for(int i=0;i<4;i++)if(c.loose_wheels&(1u<<i))f(c.c[i].loose.p);
  for(const auto& part:c.debris)f(part.b.p);
  if(c.motor.im && !c.motor_supported())f(c.motor.p);};
 auto within=[](V d,double r){return dot(d,d)<r*r;};
 bool found=within(a.body.p-b.body.p,std::sqrt(32.)+margin);
 double ra=norm(a.setup->hull.centre)+norm(a.setup->hull.half)+piece+margin,rb=norm(b.setup->hull.centre)+norm(b.setup->hull.half)+piece+margin;
 each(a,[&](V p){found|=within(p-b.body.p,rb);each(b,[&](V q){found|=within(p-q,2*piece+margin);});});
 each(b,[&](V q){found|=within(q-a.body.p,ra);});
 return found;
}
// A contact of metal needs finer steps than a drive. Only the car in contact takes them, with those it can touch:
// the others go on in the usual step, as they would with nobody in trouble.
void World::step(double h){
 flow_time-=h;
 if(flow_time<=0){air_field();flow_time+=.010;}
 auto fine=[h](const Car& c){return c.active && c.impact_window>0 && !c.settled() && h>contact_step*(1+1e-9);};
 bool any=false;for(auto& c:cars){c.party=0;any|=fine(c);}
 if(any){
  const int n=int(cars.size());
  for(int i=0;i<n;i++)if(fine(cars[i])){
   if(cars[i].party)continue;
   cars[i].party=i+1;
   for(bool grown=true;grown;){grown=false;
    for(auto& b:cars)if(b.active && b.party!=i+1)
     for(auto& a:cars)if(a.party==i+1 && near(a,b)){b.party=i+1;grown=true;break;}}
  }
  for(int i=0;i<n;i++)if(cars[i].party==i+1)step(h,i+1);
 }
 step(h,0);
}
void World::step(double h,int party){
 double finest=h;bool any=false;
 for(auto& c:cars){c.stepping=c.active && c.party==party;
  if(c.stepping){any=true;if(c.impact_window>0 && (!c.settled() || party))finest=std::min(finest,contact_step);}}
 if(!any)return;
 if(h>finest*(1+1e-9)){
  int count=int(std::ceil(h/finest));double base=clock.step;clock.step=h/count;
  for(int i=0;i<count;i++)step(clock.step,party);
  clock.step=base;return;
 }
 for(auto& c:cars)if(c.stepping){c.impact_window=std::max(0.,c.impact_window-h);
  // What leans on a rail and stands needs no fine steps for that. The first movement, or a car near it that is in a blow, brings them back.
  // A wreck on its rims trembles with a few cm/s and goes nowhere: what counts is the way, six centimetres at its ends.
  bool still=true;for(int k=0;k<2;k++){const Body& b=k?c.motor:c.body;if(k && !b.im)continue;const V off=b.p-c.stood[k];const Q q=b.q*conj(c.stood_turn[k]);
   if(dot(off,off)+4*4*(q.x*q.x+q.y*q.y+q.z*q.z)>36e-4 || dot(b.v,b.v)>.04){still=false;c.stood[k]=b.p;c.stood_turn[k]=b.q;}}
  c.calm=still?std::min(10.,c.calm+h):0;}
 // A wreck in which nothing moves costs no contacts and no joints. Its heat, its fluids and its loose wheels go on. A push that would move it by 2 cm/s, a car that comes near or work on it wakes it.
 for(auto& c:cars)if(c.stepping){if(c.lies && dot(c.body.v,c.body.v)>4e-4)c.calm=0;const bool rest=c.at_rest() && std::none_of(cars.begin(),cars.end(),[&](const Car& o){
   return &o!=&c && o.active && !o.lies && dot(o.body.v,o.body.v)>.04 && dot(o.body.p-c.body.p,o.body.p-c.body.p)<100;});
  if(rest && !c.lies)for(Body* b:{&c.body,&c.motor,&c.c[0].b,&c.c[1].b,&c.c[2].b,&c.c[3].b}){b->v=b->w=b->L={};b->sync();}
  c.lies=rest;}
 for(auto& patch:patches)if(cars[patch.a].stepping)patch.live=false;
 for(auto& a:cars)if(a.stepping){
  a.door_force[0]=a.door_force[1]={};a.shell_elastic=a.rail_elastic=0;a.before_w=a.body.w;a.before_v=a.body.v;a.struck=false;
  a.road=track->project(a.origin(),a.road);
  bool seat_load=!track->stations.empty() && a.road.near_rail();
  if(seat_load)start_seats(a);
  if(a.lies){
   Body was[6]={a.body,a.motor,a.c[0].b,a.c[1].b,a.c[2].b,a.c[3].b},rim[4]={a.c[0].loose,a.c[1].loose,a.c[2].loose,a.c[3].loose};
   for(auto& b:was){b.v=b.w=b.L={};}
   a.tick(h,track->stations.empty(),track.get());if(a.loose_wheels && !track->stations.empty())free_beams(a);
   a.body=was[0];a.motor=was[1];for(int i=0;i<4;i++){a.c[i].b=was[2+i];if(!a.c[i].detached)a.c[i].loose=rim[i];}
   a.acceleration={};a.held.owed=0;if(seat_load)finish_seats(a,h);
   continue;}
  a.tick(h,track->stations.empty(),track.get());if(a.loose_wheels && !track->stations.empty())free_beams(a);
  V before=a.body.v;a.shed();contacts(a);a.take_back();a.acceleration+=(a.body.v-before)/h;
  if(seat_load)finish_seats(a,h);
 }
 // What came loose in one of them does not touch another before the next lines, so they can be worked out side by side.
 struct Turn{double weight;Car* on;};static thread_local std::vector<Turn> turns_;auto& turns=turns_;turns.clear();
 for(auto& a:cars)if(a.stepping && !a.lies)turns.push_back({double(a.held.h.loose_count),&a});
 if(turns.size()>1)std::stable_sort(turns.begin(),turns.end(),[](const Turn& a,const Turn& b){return a.weight>b.weight;});
 if(turns.size()>1 && turns[1].weight>0)phys::crew().run(int(turns.size()),1,[&](int i){turns[i].on->holding(h,track->stations.empty());},true);
 else for(const auto& t:turns)t.on->holding(h,track->stations.empty());
 for(auto& a:cars)if(a.stepping && !a.lies)a.shed();
 for(auto& a:cars)if(a.stepping && (a.loose_wheels || !a.debris.empty() || (a.motor.im && !a.motor_supported())))loose_contacts(a);
 for(std::size_t i=0;i<cars.size();i++)for(std::size_t j=i+1;j<cars.size();j++){
  auto& a=cars[i];auto& b=cars[j];V delta=a.body.p-b.body.p;
  if(!a.stepping||!b.stepping||(a.lies&&b.lies))continue;
  if(dot(delta,delta)>32){if(a.loose_wheels||b.loose_wheels)wheel_pairs(a,b);continue;}
  wheel_pairs(a,b);
  auto A=a.hull(),B=b.hull();V n;double depth;
  if(overlap(A,a.body,B,b.body,n,depth)){
   V va=a.body.v,vb=b.body.v;pair_hit(a,b,n,depth);
   a.acceleration+=(a.body.v-va)/h;b.acceleration+=(b.body.v-vb)/h;}
 }
 for(auto& a:cars)if(a.stepping)a.take_back();
 // What people in the car go through: how much its speed has changed within about the last fifth of a second, beside what gravity does. As a vector: the push of the
 // ground and that of the rail on the other side take each other away.
 for(auto& a:cars)if(a.stepping)a.jolt=a.jolt*(1-h/.2)+(a.body.v-a.before_v-gravity*h);
 if(!tread_contacts.empty())release_treads();
 patches.erase(std::remove_if(patches.begin(),patches.end(),[](const CollisionPatch& p){return !p.live;}),patches.end());
}
// A new car in the air of its place, let down on its wheels. That takes thousands of steps, and the next race begins with the same cars: the last of them are kept.
struct Stood {Spec spec;Sky sea,sky;std::shared_ptr<const Car> car;};
static std::shared_ptr<const Car> standing(const World& w,const double* p,double pos){
 static std::mutex door;static std::vector<Stood> all;
 Stood s;std::memcpy(&s.spec,p,sizeof s.spec);s.sea=w.sky;s.sky=w.sky.above(w.track->at(pos).p.y);
 auto known=[&]()->std::shared_ptr<const Car>{for(auto i=all.begin();i!=all.end();++i)if(!std::memcmp(&i->sky,&s.sky,sizeof s.sky) && !std::memcmp(&i->sea,&s.sea,sizeof s.sea) && !std::memcmp(&i->spec,&s.spec,sizeof s.spec)){std::rotate(i,i+1,all.end());return all.back().car;}return {};};
 {std::lock_guard<std::mutex> lock(door);if(auto c=known())return c;}
 auto made=std::make_shared<Car>(build(w,p));Car& a=*made;a.sea=s.sea;a.sky=s.sky;a.induction.core=a.induction.charge_temperature=w.sky.temperature;
 for(auto& t:a.c)t.disc.temperature=t.pads.temperature=t.carrier.temperature=t.caliper.temperature=t.fluid.temperature=w.sky.temperature;
 if(!a.fit())return {};
 a.settle();s.car=made;
 std::lock_guard<std::mutex> lock(door);if(auto c=known())return c;
 if(all.size()>=24)all.erase(all.begin());
 all.push_back(std::move(s));return made;
}
extern "C" {
World* world_new(const double* data,int n,double h){
 return world_new_course(data,n,h,nullptr);
}
World* world_new_course(const double* data,int n,double h,const double* surface){
 return world_new_road(data,n,h,surface,nullptr);
}
World* world_new_road(const double* data,int n,double h,const double* surface,const double* width){
 if(n<0 || (n && (!data || n<3)) || !std::isfinite(h) || h<0)return nullptr;
 for(int i=0;i<n;i++)for(int j=0;j<4;j++)if(!std::isfinite(data[std::size_t(i)*5+j]))return nullptr;
 if(surface)for(int i=0;i<n;i++)if(!std::isfinite(surface[2*i]) || !(std::abs(surface[2*i+1])<=1))return nullptr;
 if(width)for(int i=0;i<n;i++){const double* w=width+4*i; // NaN fails every comparison
  if(!(w[0]>=2 && w[1]>=w[0]+.5 && w[2]>=w[0]+.5 && w[1]<=60 && w[2]<=60 && w[3]>=0 && w[3]<=2*w[0]))return nullptr;}
 try{auto w=std::make_unique<World>();w->clock.step=h>0?std::min(h,.0005):.0005;
  w->track=std::make_shared<Track>(data,n,surface,width);return w.release();}catch(...){return nullptr;}
}
void world_free(World* w){delete w;}
World* world_copy(const World* w){try{return w?new World(*w):nullptr;}catch(...){return nullptr;}}
void world_assign(World* dst,const World* src){if(dst&&src&&dst->cars.size()==src->cars.size())*dst=*src;}
int car_add(World* w,const double* p,double pos,double off,double speed){
 if(!w||!std::isfinite(pos)||!std::isfinite(off)||!std::isfinite(speed)||!valid_spec(p))return -1;
 try{const auto stood=standing(*w,p,pos);if(!stood)return -2;Car a=*stood;a.place(w->track->at(pos),off,speed);
  for(std::size_t i=0;i<w->cars.size();i++)if(!w->cars[i].active){a.id=int(i);w->cars[i]=std::move(a);return int(i);}
  a.id=int(w->cars.size());w->cars.push_back(std::move(a));return w->cars.back().id;
 }catch(...){return -1;}
}
int cars_ahead(const World* w,int n,const double* specs,const double* pos){
 if(!w || n<0 || n>64 || (n && (!specs || !pos)))return -1;
 const int size=int(sizeof(Spec)/sizeof(double));for(int i=0;i<n;i++)if(!std::isfinite(pos[i]) || !valid_spec(specs+i*size))return -1;
 try{phys::crew().run(n,1,[&](int i){try{standing(*w,specs+i*size,pos[i]);}catch(...){}});return 0;}catch(...){return -1;}      // whoever fails here fails again in car_add, which says so
}
void car_respec(World* w,int i,const double* p){if(auto c=get(w,i);c&&valid_spec(p))try{c->respec(build(*w,p));}catch(...){}}
int car_adjust(World* w,int i,const double* p){
 Car* c=get(w,i);if(!c || !valid_spec(p))return -1;
 try{return c->adjust(p)?0:-2;}catch(...){return -1;}
}
int car_respec_parts(World* w,int i,const double* p,unsigned replaced){
 return car_refit(w,i,p,replaced,0);
}
int car_refit(World* w,int i,const double* p,unsigned replaced,unsigned links){
 if(links>=(1u<<20) || replaced>=65536 || !get(w,i) || !valid_spec(p))return -1;
 try{return get(w,i)->respec(build(*w,p),replaced,links)?0:-2;}catch(...){return -1;}
}
// The old car with the joints of the new one. False when a row makes no sense.
static bool stage(Car& staged,const double* rows,int stride,int count){
  for(int j=0;j<count;j++){
   auto row=rows+j*stride;if(!std::all_of(row,row+stride,[](double v){return std::isfinite(v);}) ||
     row[0]<0 || row[0]>=nj || std::floor(row[0])!=row[0])return false;
   int key=int(row[0]);staged.joint(key,row+1);
   if(stride==7){
    if((row[5]<0 || row[6]<0) && !(row[5]==-1 && row[6]==-1))return false;
    staged.joints[key].preload=row[5];staged.joints[key].breakaway=row[6];
   }
  }
 return true;
}
static int refit_staged(World* w,int i,const double* p,unsigned parts,unsigned links,const double* rows,int stride,int count){
 Car* c=get(w,i);
 if(!c || !valid_spec(p) || parts>=65536 || links>=(1u<<20) || count<0 || count>nj || (count && !rows))return -1;
 try{
  Car staged=*c;if(!stage(staged,rows,stride,count))return -1;
  if(!staged.respec(build(*w,p),parts,links))return -2;
  *c=std::move(staged);return 0;
 }catch(...){return -1;}
}
int car_refit_joints(World* w,int i,const double* p,unsigned parts,unsigned links,const double rows[][5],int count){
 return refit_staged(w,i,p,parts,links,rows?rows[0]:nullptr,5,count);
}
int car_refit_installed(World* w,int i,const double* p,unsigned parts,unsigned links,const double rows[][7],int count){
 return refit_staged(w,i,p,parts,links,rows?rows[0]:nullptr,7,count);
}
// A refit in one row: replaced, links, kg of fuel burnt since the specification was made, height above the sea, how many joints, the specification, the joints as in car_refit_installed().
constexpr int refit_head=5,spec_size=sizeof(Spec)/sizeof(double);
static bool refit_row(const double* v,int n){
 return v && n>=refit_head+spec_size && v[0]>=0 && v[0]<65536 && v[1]>=0 && v[1]<(1u<<20) && v[2]>=0 && std::isfinite(v[2]) && std::abs(v[3])<9000 && v[4]>=0 && v[4]<=nj && n==refit_head+spec_size+7*int(v[4]) && valid_spec(v+refit_head);
}
// The parts of a car and what their solver knows are most of its memory, and a refit does not look at them. So they wait beside it while the car is copied.
struct Aside {Car& c;Holdings held;explicit Aside(Car& car):c(car),held(std::move(car.held)){}~Aside(){c.held=std::move(held);}Aside(const Aside&)=delete;};
// What a refit is made from, but for the fuel that burns meanwhile.
static std::vector<double> refit_asked(const double* v,int n){std::vector<double> l(v,v+n);l[0]=l[2]=0;return l;}
int car_refit_ahead(World* w,int i,const double* v,int n,int steps){
 Car* c=get(w,i);if(!c || !refit_row(v,n) || steps<0)return -1;
 try{
  Aside parts(*c);Car staged=*c;if(!stage(staged,v+refit_head+spec_size,7,int(v[4])))return -1;
  Refit& r=w->refits[i];auto asked=refit_asked(v,n),from=staged.handed_on();
  if(!r.car || r.asked!=asked || r.from!=from){
   r=Refit{};r.build=build(*w,v+refit_head);r.car=staged.renewed(r.build,unsigned(v[1]),v+3);if(!r.car){w->refits.erase(i);return -2;}
   r.asked=std::move(asked);r.from=std::move(from);}
  if(r.rest.done<Car::Rest::all)r.car->settle(r.rest,steps);
  return Car::Rest::all-r.rest.done;
 }catch(...){w->refits.erase(i);return -1;}
}
int car_refit_whole(World* w,int i,const double* v,int n){
 Car* c=get(w,i);if(!c || !refit_row(v,n))return -1;
 try{
  const int left=car_refit_ahead(w,i,v,n,Car::Rest::all);if(left)return left;          // all that has not been done yet
  {Aside parts(*c);Car staged=*c;if(!stage(staged,v+refit_head+spec_size,7,int(v[4])))return -1;
  const Refit& r=w->refits[i];if(!staged.respec(r.build,unsigned(v[0]),unsigned(v[1]),r.car.get()))return -2;
  if(v[2]>0){staged.fuel=std::max(0.,staged.fuel-v[2]);staged.mass_update();}
  *c=std::move(staged);}
  c->held.started=false;c->air_pushes();w->refits.erase(i);return 0;
 }catch(...){return -1;}
}
void car_remove(World* w,int i){
 if(w)w->refits.erase(i);
 if(auto c=get(w,i)){
  w->release_treads(i);c->active=false;
  w->patches.erase(std::remove_if(w->patches.begin(),w->patches.end(),
                    [i](const CollisionPatch& p){return p.a==i || p.b==i;}),w->patches.end());
 }
}
int car_mount_rates(World* w,int i,const double rates[4]){
 Car* c=get(w,i);if(!c || !rates)return -1;
 for(int k=0;k<4;k++)if(!std::isfinite(rates[k]) || rates[k]<0)return -1;
 std::copy(rates,rates+4,c->mount_k);c->individual_mounts=true;return 0;
}
void car_input(World* w,int i,const double in[8]){if(auto c=get(w,i);c&&in)for(int j=0;j<8;j++)c->input[j]=std::isfinite(in[j])?in[j]:0;}
int car_starter(World* w,int i,int held){if(auto c=get(w,i)){c->starter_key=held!=0;return 0;}return -1;}
int car_clutch(World* w,int i,double pedal){if(auto c=get(w,i);c&&std::isfinite(pedal)){c->clutch_foot=clip(pedal,0,1);return 0;}return -1;}
void car_joint(World* w,int i,int j,const double p[4]){if(auto c=get(w,i);c&&p){c->calm=0;c->joint(j,p);}}
int world_air(World* w,double kelvin,double pascal,double humidity){
 if(!w || !(kelvin>200 && kelvin<340) || !(pascal>3e4 && pascal<1.2e5) || !(humidity>=0 && humidity<=1))return -1;
 w->sky={kelvin,pascal,humidity,moist_density(kelvin,pascal,humidity)};
 for(auto& c:w->cars){c.sea=w->sky;c.aero_age=0;}return 0;}
void world_step(World* w,double dt){if(w){
 for(auto& c:w->cars){for(auto& sample:c.scrapes)sample.load=0;for(auto& t:c.c)t.kerb_load=t.stop_load=0;}
 w->clock.advance(dt,[&](double h){w->step(h);});}}
int car_uprights(const World* w,int i,double* out){
 if(!w || !out || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active)return -1;
 for(const auto& t:w->cars[i].c){put(out,t.b.p);put(out+3,t.b.q);out[7]=t.detached;out+=8;}
 return 4;
}
int car_state(const World* w,int i,double* out){if(!w || !out || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active)return -1;
 State state{};w->cars[i].state(state,w->clock.time);
 auto r=w->track->project(w->cars[i].origin(),w->cars[i].road);state.s[0]=r.s;state.y[0]=r.y;auto forward=w->cars[i].body.R.z;state.yaw[0]=std::atan2(-dot(forward,r.left),dot(forward,r.ahead));
 if(!w->posts.empty() && !w->track->stations.empty()){
  double x;int key=2*w->track->rail_span(r,w->cars[i].origin(),x)+(r.y>0);
  for(const auto& post:w->posts)if(post.id==key){state.rail_set[0]=post.section.set;state.rail_broken[0]=post.broken();break;}
 }
 state.jolt[0]=norm(w->cars[i].jolt);
 std::memcpy(out,&state,sizeof state);return sizeof state/sizeof(double);}
int car_joints(World* w,int i,double* out){auto c=get(w,i);if(!c||!out)return -1;
 c->drain();for(int j=0;j<nj;j++){auto& a=c->seen[1][j];out[3*j]=a.peak;out[3*j+1]=a.slip;out[3*j+2]=c->joints[j].broken;a.peak=a.slip=0;}return nj;}
int world_events(World* w,double* out,int max){if(!w||!out||max<0)return -1;
 int n=std::min(max,w->count);for(int i=0;i<n;i++){std::memcpy(out+i*7,&w->events[w->first],sizeof(Event));
  w->first=(w->first+1)%w->events.size();}w->count-=n;return n;}
// For checks: which loose parts have gone out through one that is still fixed (rows part, part), and first where the engine stands in the shell against where it was built (x, y, z).
int world_passed(World* w,int i,double* place,int* out,int max){
 if(!w || i<0 || std::size_t(i)>=w->cars.size() || !place || (!out && max))return -1;
 auto& c=w->cars[i];const V d=transpose(c.body.R)*(c.motor.p-c.body.p)+c.cg-c.setup->engine_pos;put(place,d);
 if(!c.held.any())return 0;
 int n=0;for(const auto& x:c.held.h.passed())if(n<max){out[2*n]=x[0];out[2*n+1]=x[1];n++;}
 return n;
}
int world_loose(const World* w,double* out,int max){
 if(!w||max<0||(!out && max))return -1;
 int n=0;for(auto& c:w->cars)if(c.active){
  auto append=[&](int j,const Body& b,V at=V{}){if(n>=max)return;double* row=out+15*n++;put(row+12,at);
   row[0]=c.id;row[1]=j;put(row+2,b.p);put(row+5,b.q);put(row+9,b.v);};
  for(int i=0;i<4;i++)if(c.c[i].detached && c.setup->s.wheel_mass[i]>0)
   append(c.joints[J_wheel+i].broken?J_wheel+i:J_hub+i,c.c[i].loose);
  for(auto& part:c.debris)append(PART_ROW+part.part,part.b,part.centre);
  if(!c.motor_supported() && c.motor.im)append(J_engine_mount,c.motor);
  for(int i=0;i<4;i++){bool held=alive(c,J_coil_top+i)&&alive(c,J_coil_bottom+i);
   for(int j=0;j<5;j++)held|=alive(c,J_link_in+5*i+j)&&alive(c,J_link_out+5*i+j);
   if(!held)append(J_link_out+5*i,c.c[i].b);}
 }
 return n;
}
double world_ground(const World* w,double x,double z){
 if(!std::isfinite(x) || !std::isfinite(z))return std::numeric_limits<double>::quiet_NaN();
 return w?w->track->ground({x,0,z}):0;
}
int car_measure_installed(const double* p,const double joints[][4],const double clamps[][2],double* out){if(!valid_spec(p)||!out)return -1;
 try{Spec spec;std::memcpy(&spec,p,sizeof spec);Car c(std::make_shared<Build>(spec));
  if(!c.fit())return -3;
  if(joints){
   for(int j=0;j<nj;j++){
    c.joint(j,joints[j]);
    if(!clamps || (clamps[j][0]==-1 && clamps[j][1]==-1))continue;
    if(!std::isfinite(clamps[j][0]) || !std::isfinite(clamps[j][1]) || clamps[j][0]<0 || clamps[j][1]<0)return -1;
    c.joints[j].preload=clamps[j][0];c.joints[j].breakaway=clamps[j][1];
   }
  }
  c.settle();
  Measure m{};int code=c.measure(m);if(!code)std::memcpy(out,&m,sizeof m);return code;}catch(...){return -1;}}
int car_measure(const double* p,const double joints[][4],double* out){return car_measure_installed(p,joints,nullptr,out);}
static Thread thread(const double* p){return {p[0],p[1],p[2],p[3],p[4],p[5],p[6],p[7]};}
double bolt_clamp(const double* p,double turns){return thread(p).preload(turns);}
double bolt_torque(const double* p,double f){return thread(p).torque(f);}
double bolt_loosen(const double* p,double f,double slip,double cycles){return thread(p).loosen(f,slip,cycles);}
}
