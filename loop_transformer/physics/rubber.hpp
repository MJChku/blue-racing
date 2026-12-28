#pragma once
#include <algorithm>

namespace phys {

// Measured log-speed peaks at the reference temperature and mean pressure.
struct RubberPeak { double amplitude, speed, width_decades; };
struct RubberCurve {
    RubberPeak adhesion, hysteresis;
    double reference_temperature, wlf_c1, wlf_c2; // K, dimensionless, K
    double reference_pressure, pressure_exponent; // Pa, positive for weakening
};
double rubber_friction(const RubberCurve& material, double slip_speed,
                       double temperature, double mean_pressure);

// Equal-width strips, ordered from negative to positive transverse coordinate.
struct StripLoads { double fraction[3]; };
StripLoads strip_loads(double inclination, double width, double indentation,
                      double crown_height); // rad (small angle), m, m, m
double flex_loss_arm(double radius,double deflection,double loss_factor); // m
double hot_shear_fraction(double temperature,double onset,double interval); // K
struct BrushPatch {
    double length;     // m, entry at x=+length/2, transport toward -x
    double stiffness;  // N/m, tangential stiffness integrated over the patch
    double load, friction; // N, dimensionless static breakaway coefficient
    double sliding_friction = 0; // coefficient at sliding speed; zero uses friction
};
struct BrushMotion {
    double transport_speed; // m/s, nonnegative
    double slip_x, slip_y;  // m/s, material relative to opposing surface at centre
    double spin;            // rad/s about +z, local slip_y += spin*x
};
// Normalized scalar force and signed trail moment divided by (load * length).
struct ParabolicTraction {double force, moment, sliding_share;};
inline ParabolicTraction traction_at_fraction(double stat,double moving,double slide){
    if(slide>=1)return {moving,0,1};
    const double stick=1-slide;
    return {3*stat*slide*stick*stick+moving*slide*slide*(1+2*stick),
            stick*stick*slide*(.5*stat*stick-1.5*(stat-moving)*slide),slide};
}
// Greatest force over load of such a contact: between full hold and full sliding, where d/dx [3 s x (1-x)^2 + m x^2 (3-2x)] = 0.
inline double traction_peak(double stat,double moving){
    if(stat<=0)return 0;
    moving=std::clamp(moving,0.,stat);
    return traction_at_fraction(stat,moving,stat/(3*stat-2*moving)).force;
}
inline ParabolicTraction parabolic_traction(double stat,double moving,double demand){
    if(stat<=0 || demand<=0)return {};
    return traction_at_fraction(stat,std::clamp(moving,0.,stat),demand/(3*stat));
}
// Trial shear components are normalized by total normal load. The adhered
// interval supports elastic stress, the sliding interval opposes local motion.
struct BrushWeights {double elastic, sliding, elastic_trail, sliding_trail;};
inline BrushWeights brush_weights(double fraction,double moving){
 const double x=std::min(1.,fraction),u=1-x,uu=u*u,xx=moving*x*x;
 return {uu,xx*(1+2*u),uu*((2./3.)*u-.5),1.5*uu*xx};
}
// Share of the shear stiffness across the patch that is left when the casing twists under the
// aligning moment. The bare foundation is proportional to load, and so is the patch length, so
// C = C0 N/(1+(N/N1)^2) with its greatest value at the load N1. Unity at the reference load.
inline double casing_twist(double load,double reference,double peak){
 const double a=reference/peak,b=load/peak;return (1+a*a)/(1+b*b);
}
struct BrushResult {
    double force_x, force_y, moment_z; // N, N, N m, acting on the material
    double sliding_share, heat_rate;   // sliding fraction of patch length, W
};
BrushResult brush_patch(const BrushPatch& patch, const BrushMotion& motion);
BrushResult brush_row(const BrushPatch& patch, const BrushMotion& motion, int cells);
double relax_slip(double previous, double target, double transport_speed,
                  double patch_length, double dt);
double rolling_loss_force(double normal_load, double loss_offset, double radius); // magnitude, N
double abrasion_volume(double friction_energy, double specific_wear); // J, m^3/J -> m^3

} // namespace phys
