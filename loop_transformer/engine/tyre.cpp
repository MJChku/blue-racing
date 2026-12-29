#include "internal.hpp"
void Car::split_hub(int i){
 auto& t=c[i];const auto& a=setup->c[i];auto& s=setup->s;auto& b=t.b;
 V centre=hub(i),r=centre-b.p;Q face=orient(i);
 double mass=std::max(.01,s.wheel_mass[i]),diam=std::max(.01,s.wheel_diam_inertia[i]);
 t.loose.q=face;t.loose.set_mass(mass,diag({.015*a.spinI,diam,diam}));
 t.hub_block.remaining=0;t.loose.p=centre;t.loose.v=b.velocity(r);t.loose.L=inverse(t.loose.inv_world)*b.w;t.loose.sync();
 MassProperties residual;residual.add(a.mass,a.centre,a.inertia);
 residual.add(-s.wheel_mass[i],a.hub,diag({-.015*s.wheel_spin_inertia[i],-s.wheel_diam_inertia[i],-s.wheel_diam_inertia[i]}));
 V com=residual.centre();b.redistribute(residual.mass,residual.central(),com-t.centre);t.centre=com;t.flex=true;
}
// The wheel on a hub that has play. Two rows of balls between clamped flanges give 11 kN m per degree (estimate); slack bolts give less by `factor`.
void Car::bearing(int i,double h){
 auto& t=c[i];auto& a=setup->c[i];auto& mount=joints[J_wheel+i];auto& hub_joint=joints[J_hub+i];V load{},moment{};
 Joint play;play.factor=std::min(mount.factor,hub_joint.factor);play.play=mount.play+hub_joint.play;Row rows[6];int n=0;
 const M face=t.b.R*basis(a.face);const V hub=t.b.R*(a.hub-t.centre),apart=t.loose.p-t.b.p-hub;
 // Three points round the hub hold it along the axle and against leaning, two hold it up and against turning with the wheel, one holds it lengthwise.
 auto hold=[&](V at,V along,double share){const V ra=hub+face*at,rb=t.loose.R*at;
  rows[n++]={along,ra,rb,dot(apart+rb-face*at,along),share*1e8,share*2900,&play};};
 for(V at:{V{0,.065,0},V{0,-.0325,.0563},V{0,-.0325,-.0563}})hold(at,face.x,1);
 hold({0,0,.0563},face.y,1.5);hold({0,0,-.0563},face.y,1.5);hold({},face.z,3);
 if(!t.hub_block.apply_loose(t.b,t.loose,rows,h)){t.hub_block.remaining=0;connect(t.b,t.loose,rows,h);}
 for(const auto& r:rows){const V f=r.n*-r.applied;load+=f;moment+=cross(r.rb,f);}
 M axes=basis(t.loose.q);const unsigned slides=World::seats(*this,i,load,moment,axes,axes.x*(i%2?-1.:1.),t.spin_moment);
 // The load stands still and the rim turns, so a rim that slides goes round its clearance once a turn. The housing only moves as the load does.
 if(slides&2)mount.slip+=mount.give()*std::abs(t.spin.speed)*h;
 if(slides&1 && hub_joint.give()>0){
  V v=t.loose.v-t.b.velocity(t.loose.p-t.b.p);v=v-axes.x*dot(v,axes.x);hub_joint.slip+=norm(v)*h;}
}
// Bulk and surface nodes advance on their own thermal sampling interval.
// Half the mean texture depth of asphalt, .8 mm, lies below the rubber that rests on its tops.
constexpr double road_hollow=4e-4;
static void tread_heat(Corner& t,const Spec& s,int i,double radius,double width,double flow,const Sky& air,double water){
  const double dt=t.skin.elapsed;
  double exchange=.20*radiation_power(.78,s.disc_area[i],t.rim_heat.temperature,t.disc.temperature);
  t.disc=heat_added(t.disc,dt*exchange);
  t.rim_heat=heat_added(t.rim_heat,-dt*exchange);
  t.skin.elapsed=0;
  // Circumferentially averaged surface film, three equal areas coupled to the bulk.
  const double area=std::max(.0001,2*pi*radius*width/3),capacity=area*.00050*1150*1800;
  const double surface_share=heat_share(thermal_effusivity(.24,1150,1800),thermal_effusivity(1.4,2200,850));
  const double inv_volume=1/std::max(1e-8,area*s.tyre_tread[i]);
  // Every turn the tread touches cold water for the time t of the contact. Two bodies that meet exchange 2 e/sqrt(pi t) (Carslaw and Jaeger), e from both effusivities.
  double wet=0;
  if(water>0 && flow>1){
   const double rubber=thermal_effusivity(.24,1150,1800),liquid=thermal_effusivity(.6,1000,4180),chord=clip(t.load/(std::max(50000.,t.pressure)*width*.72),.055,.22);
   wet=2*rubber*liquid/(rubber+liquid)/std::sqrt(pi*chord/flow)*chord/(2*pi*radius)*std::min(1.,water/road_hollow);}
  const double gas_heat=convection_power(32,.55,t.core.temperature,t.gas.temperature);
  if(t.skin.bulk_temperature==0)t.skin.bulk_temperature=t.core.temperature;
  double conducted=0,mean_temp=0,mean_wear=0;
  for(int j=0;j<3;j++){
   const double energy=t.skin.energy[j];t.skin.energy[j]=0;
   const double temp=t.tread.temperature+t.skin.temperature[j];
   double conduction=conduction_power(.24,area,.00050,temp,t.skin.bulk_temperature);
   conducted+=conduction;
   const double cooling=convection_power(12+.9*flow+wet,area,temp,air.temperature);
   t.skin.temperature[j]=temp+(surface_share*energy-dt*(conduction+cooling))/capacity;
   t.skin.wear[j]=clip(t.wear+t.skin.wear[j]+abrasion_volume(energy,s.tyre_wear_rate[i])*inv_volume,0.,1.);
   mean_temp+=t.skin.temperature[j]/3;mean_wear+=t.skin.wear[j]/3;
  }
  t.tread={3*capacity,mean_temp};t.wear=mean_wear;
  for(int j=0;j<3;j++){t.skin.temperature[j]-=mean_temp;t.skin.wear[j]-=mean_wear;}
  const double belt_heat=conduction_power(.24,3*area,.004,t.skin.bulk_temperature,t.core.temperature);
  t.skin.bulk_temperature+=dt*(conducted-belt_heat)/(3*area*.0030*1150*1800);
  // The exposed annular sidewalls reject heat through rubber and the air film in series.
  t.side_age-=dt;
  if(t.side_age<=0){
   t.side_age=.1;
   double re=reynolds_number(1.2,std::abs(t.spin.speed)*radius,radius,1.82e-5);
   double film=std::max(5.,convection_coefficient(nusselt_rotating_disc(re,.71),.026,radius));
   double rim=std::min(radius,.254);
   t.rim_ua=film*2*pi*rim*width;
   t.side_ua=2*pi*(radius-rim)*(radius+rim)/(.004/.24+1/film);
  }
  // The metallic barrel shields the rubber from the discs. Only the bead
  // conducts back into the casing. Both faces and the barrel reject heat to air.
  double bead=conduction_power(.24,.12,.018,t.rim_heat.temperature,t.core.temperature);
  t.rim_heat=heat_added(t.rim_heat,-dt*(bead+t.rim_ua*(t.rim_heat.temperature-air.temperature)));
  t.core=heat_added(t.core,dt*(belt_heat+bead-gas_heat-t.side_ua*(t.core.temperature-air.temperature))+t.skin.rolling_energy);
  t.skin.rolling_energy=0;
  t.gas=heat_added(t.gas,dt*gas_heat);
}
// What rolls on something soft or over its own edges is braked by `share` of what the ground bears, at the lever r.
static void drag_turning(Body& b,V about,double borne,double share,double r){
 const double turns=dot(b.L,about);b.L=b.L-about*std::copysign(std::min(std::abs(turns),share*borne*r),turns);b.sync();}
static void free_ground(Car& car,int i,double h,bool plate,const Track* track){
 auto& t=car.c[i];auto& b=t.b;auto& s=car.setup->s;auto& road=car.road;
 {// The air on a wheel by itself: .58 on what it shows from the front while it turns (Fackrell and Harvey 1975), 1.17 on its side as on a flat disc (Hoerner 1965); on the upright as on a block.
  const double r=s.tyre_radius[i],wide=s.tyre_width[i];auto brake=[&](Body& o,V u,double area,double cd){const double k=h*.5*car.sky.density*cd*area*norm(u)/o.mass;o.v=o.v-u*(k/(1+k));};
  const V u=t.loose.v-car.wind,side=t.loose.R.x*dot(u,t.loose.R.x),along=u-side;
  if(t.loose.mass>0){const double speed=norm(u);if(speed>1e-6){brake(t.loose,along,2*r*wide*speed/std::max(1e-6,norm(along)),.58);brake(t.loose,side,pi*r*r*speed/std::max(1e-6,norm(side)),1.17);}}
  if(b.mass>0)brake(b,b.v-car.wind,.03,1.1);}
  t.free_previous=t.loose.p;t.loose.v.y-=G*h;t.loose.advance(h);
  Road local=track?track->project(t.loose.p,t.loose_seeded?t.loose_station:road.s):road;
  t.loose_station=local.s;t.loose_seeded=true;int surf;
  V n=plate?V{0,1,0}:surface_normal(local,t.loose.p);double g=terrain(local,t.loose.p,surf,plate);
  double depth=(g-t.loose.p.y)*n.y+rolling_radius(n,t.loose.R.x,s.tyre_radius[i]);Body ground;ground.set_mass(0,{});
  if(depth>0){Ledger loss;const double borne=impact(t.loose,ground,t.loose.p+circular_contact(n,t.loose.R.x,s.tyre_radius[i]),n,.08,.65,loss).impulse;
   drag_turning(t.loose,t.loose.R.x,borne,surf>=2?.1:.015,s.tyre_radius[i]);      // rolling resistance: asphalt .015, grass about .1 (usual values)
   car.heat+=loss.heat+loss.deformation;separate(t.loose,ground,n,depth);}
  n=plate?V{0,1,0}:surface_normal(road,b.p);g=terrain(road,b.p,surf,plate);depth=(g-b.p.y)*n.y+.104;
  if(depth>0){Ledger loss;const double borne=impact(b,ground,b.p-n*.104,n,.03,.55,loss).impulse;if(const double much=norm(b.w);much>0)drag_turning(b,unit(b.L),borne,.5,.104);      // it tumbles, see Car::strew
   car.heat+=loss.heat+loss.deformation;separate(b,ground,n,depth);}
  t.load=0;t.grip={};t.ratio=t.slip_side=t.skating=0;t.spin.speed=dot(t.loose.w,t.loose.R.x);
}
void Car::tyres(int i,double h,bool plate,const Track* track){
 auto& t=c[i];auto& a=setup->c[i];auto& s=setup->s;
 t.locked=false;t.scrub=t.flat_runout=0;
 auto& fast=joints[J_wheel+i];auto& bearing_joint=joints[J_hub+i];
 if(!t.detached && !t.flex && (fast.broken||bearing_joint.broken||fast.factor<.999||bearing_joint.factor<.999||fast.play||bearing_joint.play))
  split_hub(i);
 if(!t.detached && (fast.broken||bearing_joint.broken)){
  t.flex=false;t.detached=true;
  V total=t.loose.L+t.loose.R.x*(t.spin.speed*a.spinI);M full=inverse(t.loose.inv_local)+diag({a.spinI,0,0});
  t.loose.set_mass(t.loose.mass,full);t.loose.L=total;t.loose.sync();}
 Body& b=t.flex?t.loose:t.b;
 if(t.detached){free_ground(*this,i,h,plate,track);return;}
 V offset=t.flex?V{}:b.R*(a.hub-t.centre),centre=b.p+offset;
 V axis=t.flex?b.R.x:b.R*a.axis,normal=plate?V{0,1,0}:surface_normal(road,centre);
 V ahead=unit(cross(axis,normal)),left=cross(normal,ahead);
 double radius=s.tyre_radius[i];
 double tangent=0;
 if(t.rim_radial>0){auto rim=chord_contact(s.tyre_radius[i]*(.254/.356),t.rim_radial,t.spin.angle-t.rim_phase);
  radius-=rim.deficit;tangent=rim.tangent;}
 if(t.flat>0){
  ChordContact deepest{};
  for(auto mark:t.flats)if(mark.depth>0){
   auto cut=chord_contact(radius,mark.depth,t.spin.angle-mark.phase);
   if(cut.deficit>deepest.deficit)deepest=cut;
  }
  t.flat_runout=deepest.deficit;radius-=deepest.deficit;tangent+=deepest.tangent;
 }
 int surface;double g=patch_height(road,centre,left*(.25*s.tyre_width[i]),ahead*.055,surface,plate);
 t.surface=surface;
 V radial=cross(axis,ahead)*radius;
 double projection=-dot(radial,normal),roll_arm=radius;
 double inclination=dot(axis,normal);
 // Beyond tread contact the bead flange and folded sidewall support the
 // vehicle. A tilted circular centre plane alone vanishes at 90 degrees.
 if(std::abs(inclination)>.24){
  double bead=s.tyre_radius[i]*(.254/.356)+.014,half=.5*s.tyre_width[i];
  V sidewall=cross(axis,ahead)*bead-axis*std::copysign(half,inclination);
  double below=-dot(sidewall,normal);
  if(below>projection){radial=sidewall;projection=below;roll_arm=bead;}
 }
 double depth=projection-(centre.y-g)*normal.y;
 double scale=1-clip(depth/std::max(.001,projection),0.,.35);
 radial=radial*scale;t.radius=projection>1e-12?roll_arm*scale:0;
 // The normal reaction at an eccentric edge also exerts a spin torque.
 if(tangent!=0)radial+=ahead*tangent;
 V patch=offset+radial;
 V velocity=b.velocity(patch)-cross(axis*dot(b.w,axis),radial);
 double forward=dot(velocity,ahead),side=dot(velocity,left),normal_v=dot(velocity,normal);
 if(tangent!=0)normal_v+=t.spin.speed*dot(cross(axis,ahead),normal)*tangent;
 if(!t.burst)t.pressure=sealed_gauge_pressure(s.tyre_pressure[i],t.gas.temperature);
 else if(t.pressure>0){
  // Bead unseating vents into ambient through a torn section of the shoulder.
  double absolute=t.pressure+sky.pressure,RT=287*t.gas.temperature;
  double volume=std::max(.005,s.tyre_gas_mass[i]*287*293.15/(101325+s.tyre_pressure[i]));
  double opening=.025*std::max(.005,s.tyre_width[i]*.25);
  double mdot=gas_orifice({absolute,t.gas.temperature,absolute/RT},{sky.pressure,sky.temperature,sky.density},{287,1.4},opening,.65);
  t.pressure=std::max(0.,t.pressure-h*RT*mdot/volume);
 }
 double rate=carcass_rate(i);
 t.compression=std::max(0.,depth);
 // The unpressurised casing folds until the tread is trapped against the flange.
 double backing=t.burst?5.5e5*std::max(0.,depth-radius*(1-.254/.356)+.014):0.;
 t.load=normal_force(depth,-normal_v,rate,650)+backing;
 // A unilateral damper can unload only the available spring force.
 if(t.load>0)this->heat+=h*std::max(0.,(rate*std::max(0.,depth)+backing-t.load)*normal_v);
 double transport=std::abs(t.spin.speed*t.radius);
 double slip=forward-t.spin.speed*t.radius;
 t.ratio=braking_slip(forward,t.spin.speed*t.radius);t.slip_side=side;t.slip_forward=std::max(.5,std::abs(forward));
 double camber=dot(axis,normal);
 double sx=patch_strain(t.lagx,slip,transport,.27,h,.009,t.lagx);
 double sy=patch_strain(t.lagy,side+.055*camber*std::abs(forward),transport,.34,h,.012,t.lagy);
 const double width=std::max(.05,s.tyre_width[i]),flow=std::abs(forward);
 const double depth_left=s.tyre_tread[i]*(1-t.wear);
 double water=std::max(0.,input[4+i]);
 // A rear wheel that follows in the track of the front one finds what that one left. In a slide it runs beside the track.
 if(water>0 && i>1 && !c[i-2].detached && c[i-2].load>0 && forward>1){
  const V between=c[i-2].b.p-b.p;const double way=dot(between,body.R.z),middle=dot(body.velocity(b.p+between*.5-body.p),body.R.x);
  const double beside=std::abs(dot(between,body.R.x)-middle*way/forward),both=.5*(s.tyre_width[i]+s.tyre_width[i-2]);
  water+=clip(1-beside/both,0.,1.)*(std::min(water,c[i-2].wedge.left)-water);}
 const double water_speed=water>0?std::hypot(forward,side):0.;
 const double length=clip(t.load/(std::max(50000.,t.pressure)*width*.72),.055,.22);
 t.skin.material_time-=h;
 // The grooves are as deep as the tread that is left.
 if(water<=0)t.wedge={};
 else if(t.skin.material_time<=0)t.wedge=surface>=2?Wedge{0,water}:water_wedge(water,{length,width,s.tyre_rib[i]>0?s.tyre_rib[i]:width,depth_left*s.tyre_void[i],road_hollow},water_speed,t.pressure);
 const double solid=water>0?solid_support(water_speed,t.pressure,t.wedge.share):1;
 const double supported=t.load*solid;
 const bool refresh=t.skin.material_time<=0 || std::abs(t.load-t.skin.last_load)>.12*std::max(100.,t.load);
 if(refresh){
  t.skin.material_time=.002;t.skin.last_load=t.load;
  const double indentation=std::max(.0015,.33*t.load/std::max(1.,rate));
  const double crown=.005*clip(t.pressure*width*.064/std::max(100.,t.load)-1,-1.,2.);
  const auto bands=strip_loads(camber+.055*t.skin.lateral,width,indentation,crown);
  for(int j=0;j<3;j++){
   t.skin.fraction[j]=bands.fraction[j];t.skin.chord[j]=std::sqrt(3*bands.fraction[j]);
  }
 }
 // The catalogue friction is specified at nominal operating stress. The grid
 // separates pressure multiplicatively, so its stored reference cancels here.
 // A wider tyre carries more before it loses grip: loads count against 3.8 kN on 265 mm of width.
 const double rated=14340*width;
 const double pressure=a.rubber.grid->curve.reference_pressure*std::max(10000.,t.pressure)/250000.*
                       std::max(.1,t.load/rated);
 double off_line=road.course?std::abs(-dot(centre-road.p,road.left)-road.line):0;
 // Loose surface film covers less of the swept rubber line. Grass shears in the wet.
 double material=surface>=2?.43-.23*clip(water/.001,0.,1.):surface==1?.87:1-.065*clip((off_line-1.55)/2.5,0.,1.);
 if(t.load>0 && ((road.course && surface>=2) || t.dirt>0)){
  t.dirt=coverage(t.dirt,surface>=2?1.:0.,flow*h,surface>=2?3.:38.);
  if(t.dirt<1e-6)t.dirt=0;
  if(surface<2)material*=1-.24*t.dirt;
 }
 material*=t.burst?.28:1.;
 // Water in the hollows is sealed off by the rubber and carries it over them, so that they knead it less (Persson 2005: 20 to 30 % less grip at walking pace).
 if(water>0 && surface<2)material*=1-s.tyre_seal[i]*std::min(1.,water/road_hollow);
 const double sliding=std::sqrt(slip*slip+side*side);
 const double trial_x=s.tyre_long[i]*sx,trial_y=s.tyre_cornering[i]*casing_twist(t.load,rated,39000.*width)*sy;
 const double demand=std::sqrt(trial_x*trial_x+trial_y*trial_y);
 const double inv_speed=sliding>1e-10?1/sliding:0;
 const double slip_x=slip*inv_speed,slip_y=side*inv_speed;
 const double elastic_work=trial_x*slip+trial_y*side;
 double elastic=0,kinetic=0,moment=0,diss=0,band_power[3]{},slid=0,borne=0;
 // On yielding turf a bonded rubber patch cannot transmit more than the root mat.
 const double scaled_demand=demand/material;
 double shear_cap=1e6;
 if(road.course && surface>=2 && supported>0){
  double wet=clip(water/.001,0.,1.);
  shear_cap=soil_shear(supported,width*length,1500*(1-wet),.425-.212*wet)/supported;
 }
 for(int j=0;j<3;j++){
  const double share=t.skin.fraction[j];
  if(aligning || share<=0 || supported<=0)continue;
  // Circular indentation gives chord proportional to sqrt(strip load).
  const double chord_ratio=t.skin.chord[j];
  if(refresh || t.skin.stat[j]==0){
   const double temp=t.tread.temperature+t.skin.temperature[j];
   double stat,moving;
   a.rubber.coefficients(sliding,temp,std::max(10000.,chord_ratio*pressure),stat,moving);stat*=t.supple;moving*=t.supple;      // friction is proportional to tyre_mu
   const double strength=1-.23*(1-(1-s.tyre_used[i])*(1-t.wear-t.skin.wear[j]));       // of the whole life of the tread
   const double bond_loss=1-hot_shear_fraction(temp,s.tyre_temp_best[i]+283.15,std::max(20.,s.tyre_temp_width[i]));
   t.skin.stat[j]=strength*stat*(1-.22*bond_loss);
   t.skin.moving[j]=std::min(t.skin.stat[j],strength*moving*(1-.22*bond_loss/(1+sliding/1.4)));
   t.skin.inv_break[j]=t.skin.stat[j]>0?1/(3*t.skin.stat[j]):0;
  }
  if(t.skin.stat[j]<=0)continue;
  // Integrated shear stiffness scales with chord squared, like strip load.
  double fraction=scaled_demand*t.skin.inv_break[j],moving=material*t.skin.moving[j];
  if(surface>=2 && road.course){
   const double bound=std::min(material*t.skin.stat[j],shear_cap);
   fraction=bound>0?demand/(3*bound):1.;moving=std::min(moving,.9*shear_cap);
  }
  const auto w=brush_weights(fraction,moving);
  const double load=supported*share;
  elastic+=load*w.elastic;kinetic+=load*w.sliding;slid+=load*std::min(1.,demand>0?fraction*std::abs(trial_y)/demand:0.);borne+=load;
  moment+=load*length*chord_ratio*(w.elastic_trail*trial_y+w.sliding_trail*slip_y);
  band_power[j]=std::max(0.,load*(w.elastic*elastic_work+w.sliding*sliding));diss+=band_power[j];
 }
 // Share of the footprint that would slide from the side slip alone; the sign is that of the side slip.
 t.skating=borne>0?std::copysign(slid/borne,side):0;
 BrushResult brush{-elastic*trial_x-kinetic*slip_x,-elastic*trial_y-kinetic*slip_y,moment,0,diss};
 t.grip={brush.force_x,brush.force_y,supported,material,demand,shear_cap,road.course && surface>=2};
 t.skin.lateral=t.load>1?clip(brush.force_y/t.load,-2.,2.):0;
 double arm=flex_loss_arm(radius,clip(depth,0.,radius),.034);
 t.scrub=diss;
 double rolling=rolling_loss_force(supported,arm,std::max(.1,radius))*clip(forward,-1.,1.);
 double plough=0;
 if(road.course && surface>=2 && t.load>0){
  double bearing_stress=65000,footprint=std::max(.04,2*t.radius*.35);
  double rut=clip(t.load/(width*footprint*3.e6),0.,.045);
  plough=rut_resistance(bearing_stress,width,rut)/std::max(1.,std::hypot(side,forward));
 }
 if(surface==1)t.kerb_load=std::max(t.kerb_load,t.load);
 V force=normal*t.load+ahead*brush.force_x+left*brush.force_y;
 // A compliant bearing reports its transmitted seat forces in bearing().
 if(!t.flex){
  double axial_load=(i%2?-1:1)*dot(force,axis),squared=dot(force,force);
  bool rim=fast.resultant(axial_load,squared),hub=bearing_joint.resultant(axial_load,squared);
  if(!rim || !hub)return;
 }
 // Split the common contact wrench once between the support and the free spin axis.
 const double spray=.5*1000*width*water*water_speed;
 const double centre_of_pressure=width*(t.skin.fraction[2]-t.skin.fraction[0])/3;
 V resultant=force-ahead*rolling-(ahead*forward+left*side)*(spray+plough),contact_moment=cross(radial,force)+cross(left,normal)*(supported*centre_of_pressure);
 if(t.balance.active){t.balance.force=resultant;t.balance.moment=contact_moment+normal*brush.moment_z;}
 double axial=dot(contact_moment,axis);
 b.impulse(resultant*h,(cross(offset,resultant)+contact_moment-axis*axial+normal*brush.moment_z)*h);
 double drive_torque=i<2?0:drive[i-2];
 t.spin.kick(axial*h);t.spin_moment=axial;
 t.spin.kick(drive_torque*h);
 double bias=i<2?s.balance_bar[0]:1-s.balance_bar[0];
 double pedal=brake;
 if(i<2 && s.esc_gain[0]>0 && (i==0)==(side<0) && std::abs(side)>=setup->esc_tangent*t.slip_forward){
  double angle=std::abs(std::atan2(side,t.slip_forward));
  if(angle>s.esc_threshold[0])pedal+=std::min(s.esc_max[0],s.esc_gain[0]*angle);
 }
 if(s.abs_on[0] && std::abs(forward)>2.5)
  t.abs=clip(t.abs+h*(t.ratio<-s.abs_slip[i/2]?-s.abs_release[0]:s.abs_apply[0]),.12,1.);
 else t.abs=1;
 double grab=0,pad=0,before=t.spin.speed,heat=0;
 // Residual pressures below 0.01 Pa cannot move the piston seal.
 if(pedal<1e-10 && t.line<.01)t.line=0;
 if(pedal>=1e-10 || t.line>0){
  // The stability control adds pressure at one wheel with a pump of its own.
  const double line=master[i/2]+(pedal-brake)*s.pedal_force[0]*s.pedal_ratio[0]*bias/std::max(1e-6,s.master_area[i/2]),slow=setup->line_resistance[i/2]*line_demand(i).rate(t.line);
  t.line+=(line-t.line)*h/(slow+h);
  pad=sample(s.pad_temp,s.pad_mu+5*i,5,t.disc.temperature-273.15);
  if(alive(*this,J_caliper+i)&&alive(*this,J_disc+i)&&t.pad_wear<s.pad_depth[i])
   grab=friction_torque(piston_force(t.line*t.abs,2*s.piston_area[i]),pad,s.pad_radius[i]);
  if(grab>0){Body& holder=t.b;grab=caliper_capacity(i,holder,axis,grab,h);heat=axial_friction(holder,t.spin,axis,grab*h);}      // the caliper sits on the upright, also when the hub has play
 }
 if(heat>0){
  double pad_area=std::max(.001,s.pad_face[i]),swept=2*pi*s.pad_radius[i]*.052;
  double T=t.disc.temperature;
  t.pad_wear=std::min(s.pad_depth[i],t.pad_wear+wear_depth(heat,pad,3e8,2*pad_area,hot_wear(3e-5*s.pad_wear_factor[i],T,623.15,180)));
  double loss=wear_depth(heat,pad,2e9,2*swept,hot_wear(8e-5,T,773.15,200));
  t.disc_wear+=loss;t.disc.capacity=std::max(.1,s.disc_mass[i]-s.disc_density[i]*2*swept*t.disc_wear)*s.disc_specific_heat[i];
 }
 t.braking=(before-t.spin.speed)*t.spin.inertia/h;
 t.locked=grab>0 && !t.flex && std::abs(t.spin.speed-dot(b.w,axis))<1e-9 && std::abs(t.braking)<grab*.99;
 if(t.locked){t.free_inverse=b.inv_local;lock_axis(b,t.spin,t.flex?V{1,0,0}:a.axis);}

 this->heat+=heat+(diss+dissipated_power(rolling,forward)+spray*water_speed*water_speed+plough*(forward*forward+side*side))*h;
 const double worn=abrasion_volume(h*diss,s.tyre_wear_rate[i]);
 if(!aligning){
  for(int j=0;j<3;j++)t.skin.energy[j]+=h*band_power[j];
  t.skin.rolling_energy+=h*dissipated_power(rolling,forward)*.68;
  t.skin.duct_distance+=h*std::max(0.,flow-wake_front);t.skin.elapsed+=h;
 }
 if(t.skin.elapsed>=.008){
  const double dt=t.skin.elapsed,wind=t.skin.duct_distance/dt;t.skin.duct_distance=0;
  tread_heat(t,s,i,radius,width,flow,sky,water);brake_heat(i,dt,wind);
 }
 if(heat>0){const double share=setup->disc_share[i];t.disc=heat_added(t.disc,heat*share);t.pads=heat_added(t.pads,heat*(1-share));}
 if(std::abs(forward)>3 && std::abs(t.spin.speed*t.radius)<.05*std::abs(forward)){
  double phase=std::remainder(t.spin.angle,2*pi);
  int index=(int(std::nearbyint(phase*(24/(2*pi))))+24)%24;
  auto& mark=t.flats[index];if(mark.depth==0)mark.phase=phase;
  mark.depth=std::min(s.tyre_tread[i],mark.depth+worn/(length*width));
  if(mark.depth>=t.flat){t.flat=mark.depth;t.flat_phase=mark.phase;}
 }
 if(s.tyre_balance[i]!=0){
  M orientation=basis(orient(i));V dir=orientation.y*std::cos(t.spin.angle)+orientation.z*std::sin(t.spin.angle);
  b.at(dir*(s.tyre_balance[i]*t.spin.speed*t.spin.speed*h),offset);}
 if(t.wear>=1 || t.core.temperature>485)t.burst=true;
}

// Each wheel: force ahead and to the left in N, load in N, the greatest force this contact could give now, the share of it in use, and
// the share of the contact that slides. A share falls again beyond the peak: then the last number stands near one.
int car_grip(const World* world,int id,double* out){
 if(!world || !out || id<0 || std::size_t(id)>=world->cars.size() || !world->cars[id].active)return -1;
 const auto& car=world->cars[id];
 for(int i=0;i<4;i++){
  const auto& t=car.c[i];const auto& g=t.grip;double most=0,sliding=0,weight=0;
  for(int j=0;j<3;j++){
   const double share=t.skin.fraction[j];if(share<=0 || t.skin.stat[j]<=0 || g.carried<=0)continue;
   double stat=g.material*t.skin.stat[j],moving=g.material*t.skin.moving[j];
   if(g.turf){stat=std::min(stat,g.cap);moving=std::min(moving,.9*g.cap);}
   most+=g.carried*share*traction_peak(stat,moving);sliding+=share*std::min(1.,stat>0?g.demand/(3*stat):1.);weight+=share;
  }
  const double force=std::hypot(g.ahead,g.left);
  *out++=g.ahead;*out++=g.left;*out++=t.load;*out++=most;*out++=most>0?std::min(1.,force/most):0;*out++=weight>0?sliding/weight:0;
 }
 return 4;
}
int car_tread_marks(const World* world,int id,double* out){
 if(!world || !out || id<0 || std::size_t(id)>=world->cars.size() || !world->cars[id].active)return -1;
 for(const auto& corner:world->cars[id].c)for(auto mark:corner.flats){*out++=mark.phase;*out++=mark.depth;}
 return 0;
}

int car_tread_bands(const World* world,int id,double* out){
 if(!world || !out || id<0 || std::size_t(id)>=world->cars.size() || !world->cars[id].active)return -1;
 for(int i=0;i<4;i++){
  const auto& t=world->cars[id].c[i];
  for(int k=0;k<3;k++){
   const int j=i%2?2-k:k; // Inboard first, both sides.
   out[6*i+2*k]=t.tread.temperature+t.skin.temperature[j]-273.15;
   out[6*i+2*k+1]=t.wear+t.skin.wear[j];
  }
 }
 return 0;
}

// Pad bracket takes tangential force at the pad radius. At lock use the
// rotor/support relative momentum, since line pressure is only a torque ceiling.
double Car::caliper_capacity(int i,Body& support,V axis,double torque,double h){
 auto& t=c[i];auto& joint=joints[J_caliper+i];double radius=setup->s.pad_radius[i];
 if(radius<=0 || joint.broken)return 0;
 double relative=t.spin.speed-dot(support.w,axis);
 double inv=1/t.spin.inertia+dot(axis,support.inv_world*axis);
 double requested=std::min(torque,std::abs(relative)/(inv*h));
 double seat=seat_fraction(joint,t.caliper_seat,radius*relative,h,requested/radius);
 double carried=std::min(requested,torque*seat);
 auto& bolts=joints[J_disc+i];
 if(bolts.broken)return 0;
 const double pitch=.082; // Hat fastener pitch radius, m.
 double fraction=1;
 if(bolts.give()>0 && carried>0){
  double inertia=setup->s.disc_mass[i]*radius*radius;
  fraction=t.disc_seat.fraction(bolts,std::copysign(carried/pitch,relative),std::max(.01,inertia)/(pitch*pitch),h);
 }
 if(!joint.reaction(0,carried/radius)||!bolts.reaction(0,carried*fraction/pitch))return 0;
 // At low speed requested torque can already be limited by relative momentum.
 if(fraction<1)return carried*fraction;
 return torque*seat;
}
