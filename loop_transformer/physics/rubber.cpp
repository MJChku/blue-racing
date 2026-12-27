#include "rubber.hpp"

#include <algorithm>
#include <cmath>

namespace phys {
// Three unilateral parallel springs. Solve their common displacement for
// a prescribed total load, removing unloaded strips from the active set.
StripLoads strip_loads(double slope,double width,double indentation,double crown){
    const double tilt=slope*width/(3*std::max(.0001,indentation));
    const double curve=crown/std::max(.0001,indentation);
    double gap[]={tilt-curve/3,2*curve/3,-tilt-curve/3};
    if(std::min({gap[0],gap[1],gap[2]})>=-1)
        return {{(1+gap[0])/3,(1+gap[1])/3,(1+gap[2])/3}};
    double level=1;
    for(int k=0;k<2;k++){
        double sum=0;int count=0;
        for(double x:gap)if(level+x>0){sum+=x;count++;}
        level=(3-sum)/std::max(1,count);
    }
    return {{std::max(0.,level+gap[0])/3,std::max(0.,level+gap[1])/3,
             std::max(0.,level+gap[2])/3}};
}
double flex_loss_arm(double radius,double deflection,double loss_factor){
    return loss_factor*std::sqrt(std::max(0.,deflection*(2*radius-deflection)));
}
double hot_shear_fraction(double temperature,double onset,double interval){
    const double x=std::max(0.,(temperature-onset)/interval);
    return 1/(1+x*x);
}


namespace {

double peak(RubberPeak p, double reduced_log_speed) {
    if (p.speed <= 0 || p.width_decades <= 0) return 0;
    const double z = (reduced_log_speed - std::log10(p.speed)) / p.width_decades;
    return p.amplitude * std::exp(-0.5 * z * z);
}

double kinetic_load(const BrushPatch& p) {
    const double mu = p.sliding_friction > 0 ? std::min(p.sliding_friction,p.friction) : p.friction;
    return mu*p.load;
}

void finish_power(BrushResult& r, const BrushMotion& m) {
    r.heat_rate = std::max(0.0,-(r.force_x*m.slip_x+r.force_y*m.slip_y+r.moment_z*m.spin));
}

BrushResult straight(const BrushPatch& p, const BrushMotion& m, double speed) {
    if (speed == 0) return {};
    const double stat = p.friction*p.load, kinetic = kinetic_load(p);
    const double demand=m.transport_speed>0?p.stiffness*p.length*speed/(2*m.transport_speed):3*stat;
    const auto shear=parabolic_traction(stat,kinetic,demand);
    return {-shear.force*(m.slip_x/speed),-shear.force*(m.slip_y/speed),
            p.length*shear.moment*(m.slip_y/speed),shear.sliding_share,shear.force*speed};
}

// At breakaway |v/(1-t) + (0,spin_edge)| = threshold. The ray starts
// inside the circle, so only its outward intersection is admissible.
double sliding_length(const BrushMotion& m, double speed, double spin_edge, double threshold) {
    if (std::hypot(m.slip_x,m.slip_y+spin_edge) > threshold) return 1;
    if (speed == 0) return 0;
    const double normal = spin_edge*(m.slip_x/speed);
    const double along = spin_edge*(m.slip_y/speed);
    const double radial = std::sqrt(std::max(0.0,(threshold-normal)*(threshold+normal)));
    // Rationalize the distance when subtracting two nearby positive values.
    if (along > 0) {
        const double gap = (threshold-std::abs(spin_edge))*(threshold+std::abs(spin_edge));
        return gap > 0 ? std::min(1.0,speed*(radial+along)/gap) : 1;
    }
    return radial > along ? std::min(1.0,speed/(radial-along)) : 1;
}

void sliding_interval(BrushResult& r, const BrushPatch& p, const BrushMotion& m,
                      double kinetic, double spin_edge, double start, double end) {
    // Four-point Gauss-Legendre; split at a change of sign of transverse slip.
    constexpr double nodes[] = {-0.8611363115940526,-0.3399810435848563,
                                  0.3399810435848563, 0.8611363115940526};
    constexpr double weights[] = {0.3478548451374539,0.6521451548625461,
                                   0.6521451548625461,0.3478548451374539};
    const double half = (end-start)/2, mid = (end+start)/2;
    // Work in normalized velocity units for the direction calculation.
    const double unit = std::max({std::abs(m.slip_x),std::abs(m.slip_y),std::abs(spin_edge)});
    const double vx = m.slip_x/unit, centre_y = m.slip_y/unit, edge_y = spin_edge/unit;
    for (int i=0; i<4; ++i) {
        const double t = mid+half*nodes[i], arm = 0.5-t;
        const double vy = centre_y+2*edge_y*arm;
        const double speed = std::sqrt(vx*vx+vy*vy);
        if (speed == 0) continue;
        const double scale = -6*kinetic*t*(1-t)*half*weights[i]/speed;
        r.force_x += scale*vx;
        r.force_y += scale*vy;
        r.moment_z += scale*vy*arm*p.length;
    }
}
} // namespace

double rubber_friction(const RubberCurve& m, double speed, double temperature, double pressure) {
    if (speed == 0 || pressure <= 0 || m.reference_pressure <= 0 || m.wlf_c2 <= 0) return 0;
    const double delta = std::max(temperature-m.reference_temperature, -m.wlf_c2/2);
    const double log_speed = std::log10(std::abs(speed)) - m.wlf_c1*delta/(m.wlf_c2+delta);
    return (peak(m.adhesion, log_speed) + peak(m.hysteresis, log_speed))
           * std::pow(pressure/m.reference_pressure, -m.pressure_exponent);
}

BrushResult brush_patch(const BrushPatch& p, const BrushMotion& m) {
    if (p.length <= 0 || p.load <= 0 || p.stiffness <= 0 || p.friction <= 0) return {};
    const double speed = std::hypot(m.slip_x,m.slip_y);
    const double edge = m.spin*p.length/2;
    if (edge == 0) return straight(p,m,speed);

    BrushResult result{};
    double h = 0;
    if (m.transport_speed > 0) {
        const double k = p.stiffness*p.length/m.transport_speed;
        result.sliding_share = sliding_length(m,speed,edge,6*p.friction*p.load/k);
        h = 1-result.sliding_share;
        const double area = k*h*h;
        result.force_x = -area*m.slip_x/2;
        result.force_y = -area*(m.slip_y/2+edge*(0.5-h/3));
        result.moment_z = -p.length*area*(m.slip_y*(0.25-h/3)+edge*(1-h)*(1-h)/4);
    } else result.sliding_share = 1;
    if (h < 1) {
        const double kinetic = kinetic_load(p);
        const double reversal = 0.5+0.5*(m.slip_y/edge);
        if (reversal > h && reversal < 1) {
            sliding_interval(result,p,m,kinetic,edge,h,reversal);
            h = reversal;
        }
        sliding_interval(result,p,m,kinetic,edge,h,1);
    }
    finish_power(result,m);
    return result;
}

BrushResult brush_row(const BrushPatch& p, const BrushMotion& m, int cells) {
    if (cells <= 0 || p.length <= 0 || p.load <= 0 || p.stiffness <= 0 || p.friction <= 0)
        return {};
    if (m.slip_x == 0 && m.slip_y == 0 && m.spin == 0) return {};
    BrushResult r{};
    const double dt = 1.0/cells, kinetic = kinetic_load(p);
    const double turn = m.spin*p.length;
    const double k = m.transport_speed > 0 ? p.stiffness*p.length/m.transport_speed : 0;
    bool sliding = m.transport_speed <= 0;
    double prev = 0, qx = 0, qy = 0;
    int sliding_cells = 0;
    for (int i=0; i<cells; ++i) {
        const double t = (i+0.5)*dt, arm = 0.5-t;
        const double profile = 6*t*(1-t);
        if (m.transport_speed > 0) {
            qx += k*(t-prev)*m.slip_x;
            qy += k*(t-prev)*(m.slip_y+turn*(0.5-(t+prev)/2));
            // A sliding spring can reattach if the trial shear moves inside
            // the kinetic circle. A sticking spring yields at the static circle.
            const double bound = (sliding ? kinetic : p.friction*p.load)*profile;
            sliding = std::hypot(qx,qy) > bound;
        }
        double fx = -qx*dt, fy = -qy*dt;
        if (sliding) {
            ++sliding_cells;
            const double vy = m.slip_y+turn*arm;
            const double speed = std::hypot(m.slip_x,vy);
            // Exact normal load on the cell, direction sampled at its centre.
            const double load = 6*kinetic*(t*(1-t)-dt*dt/12)*dt;
            const double nx = speed > 0 ? m.slip_x/speed : 0;
            const double ny = speed > 0 ? vy/speed : 0;
            qx = kinetic*profile*nx;
            qy = kinetic*profile*ny;
            fx = -load*nx;
            fy = -load*ny;
        }
        r.force_x += fx;
        r.force_y += fy;
        r.moment_z += p.length*arm*fy;
        prev = t;
    }
    r.sliding_share = sliding_cells*dt;
    finish_power(r,m);
    return r;
}
double relax_slip(double previous, double target, double speed, double length, double dt) {
    if (length <= 0 || dt <= 0) return previous;
    return previous + (target-previous)*(-std::expm1(-2*std::abs(speed)*dt/length));
}
double rolling_loss_force(double load, double offset, double radius) {
    return radius > 0 ? load*offset/radius : 0;
}
double abrasion_volume(double energy, double specific_wear) { return energy*specific_wear; }

} // namespace phys
