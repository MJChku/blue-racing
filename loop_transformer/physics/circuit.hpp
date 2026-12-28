#pragma once
// Direct current: a cell with inner resistance, contacts pressed together by a screw, and a motor with a constant field. SI units.
#include "motion.hpp"

namespace phys {
struct Source {double open=0,ohm=0;};                            // V without a load, ohm
// A round conductor of `length` and `area` (m, m^2).
inline double wire_resistance(double resistivity,double length,double area){return resistivity*length/area;}
// Two flat faces pressed together (Holm, Electric Contacts, 1967). They touch on force/hardness, a small part of what is seen. The current
// is squeezed through these spots, .5 resistivity sqrt(pi hardness/force), and passes the film of tarnish on them (ohm m^2). No force, no contact.
inline double contact_resistance(double resistivity,double hardness,double film,double force){
 return force>0?.5*resistivity*std::sqrt(pi*hardness/force)+film*hardness/force:std::numeric_limits<double>::infinity();
}
// Torque = constant * current - drag, and back voltage = constant * speed, with the same constant since the field does no work.
struct DirectMotor {double constant=0,ohm=0,drag=0;};           // N m/A = V s/rad, ohm, N m, all at the output shaft
struct DirectDrive {double current=0,volts=0,torque=0;};        // A, V at the motor, N m
// The shaft pulls through a one-way clutch: a load that runs ahead is let go and not held back.
inline DirectDrive direct_drive(const DirectMotor& m,Source cell,double line,double speed){
 const double all=cell.ohm+line+m.ohm;
 if(!(all<1e9) || m.constant<=0)return {0,cell.open,0};
 const double current=std::max({0.,m.drag/m.constant,(cell.open-m.constant*std::max(0.,speed))/all});
 const double able=std::min(current,std::max(0.,cell.open/all));
 return {able,cell.open-able*(cell.ohm+line),std::max(0.,m.constant*able-m.drag)};
}
}
