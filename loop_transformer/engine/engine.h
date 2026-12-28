#pragma once
#ifdef __cplusplus
extern "C" {
#endif
#if defined(__GNUC__)
#pragma GCC visibility push(default)
#endif
typedef struct World World;
World *world_new(const double *track,int stations,double step);
/* Optional pair per station: racing line right offset (m), signed bowl crossfall (rise/run). */
World *world_new_course(const double *track,int stations,double step,const double *surface);
// width: rows of half the tarmac, left rail, right rail and concrete lane, in metres; NULL is a 12 m road with rails at 10 m.
World *world_new_road(const double *track,int stations,double step,const double *surface,const double *width);
void world_free(World*);
World *world_copy(const World*);
void world_assign(World *to,const World *from);
/* car_add returns a stable id, -1 invalid spec, -2 incompatible link lengths. */
int car_add(World*,const double *spec,double s,double y,double speed);
void car_respec(World*,int car,const double *spec);
int car_adjust(World*,int car,const double *spec); /* what loose screws change on the move: same motion, 0 when taken */
/* Replacement bits: tyres 0..3, discs 4..7, pads 8..11, rims 12..15. FL FR RL RR within each group.
   Zero uses spec differences. Returns 0, -1 invalid arguments, -2 incompatible geometry. */
int car_respec_parts(World*,int car,const double *spec,unsigned replaced);
/* Bit i of links fits the supplied link_set for rod i, even for an identical new part. */
int car_refit(World*,int car,const double *spec,unsigned replaced,unsigned links);
/* Stage the supplied ends before fitting. Rows contain a joint index and its four car_joint values.
   The old car is retained if validation or the linkage solve fails. */
int car_refit_joints(World*,int car,const double *spec,unsigned replaced,unsigned links,
                     const double rows[][5],int count);
/* Two additional columns carry clamp and breakaway (N), or -1 for legacy values. */
int car_refit_installed(World*,int,const double*,unsigned,unsigned,const double rows[][7],int);
void car_remove(World*,int car);
/* Optional installed bracket rates in N/m, FL FR RL RR. */
int car_mount_rates(World*,int car,const double rates[4]);
/* in[3] selects reverse (-1), automatic (0), or a forward gear (1..7).
   Direction changes engage below 0.75 m/s. Inputs 4..7 are local water depths in m. */
void car_input(World*,int car,const double in[8]);
void car_joint(World*,int car,int joint,const double state[4]);
void world_step(World*,double dt);
/* Upright COM world xyz, upright quaternion wxyz, detached wheel flag. Four rows of 8. */
int car_uprights(const World*,int car,double *out);
int car_state(const World*,int car,double *out);
/* [4 corners][inner, centre, outer][surface Celsius, fraction worn]. */
int car_tread_bands(const World*,int car,double *out);
/* Four fitted treads, 24 sectors of [wheel phase in radians, local loss in m]. */
int car_tread_marks(const World*,int car,double *out);
int car_joints(World*,int car,double *out);
/* Independent read-and-clear of signed axial min/max (tension positive), peak shear; N per joint. */
int car_joint_loads(World*,int car,double *out);
/* Read and clear both intervals together. Rows: peak N, slip m, separated, axial min/max N, shear max N. */
int car_joint_feedback(World*,int car,double *out);
/* Optional measured total clamp and faying-face breakaway, N. Call after car_joint. */
int car_joint_clamp(World*,int car,int joint,double preload,double transverse);
/* A person at the wheel. in: push on the steering wheel, -1 to 1 of what two arms can do, right positive; throttle; brake. Until the next call with a
   null pointer the wheel turns as the arms move it, and input[0..2] of car_input is not used. */
int car_hands(World*,int car,const double in[3]);
/* What such a person feels (feel.def), since the last call. The first call starts it. */
int car_feel(World*,int car,double *out);
/* Load on the worst of n bolts over the equal share, when the load acts away from them. */
double engine_lever(const double *points,int n,const double at[3],double grip);
/* A loose part between two stops: W and Hz of its blows. */
int engine_blows(double mass,double slide,double room,double out[2]);
int world_events(World*,double *out,int max);
/* car, joint, world position xyz, orientation wxyz, velocity xyz; 12 doubles per row. */
int world_loose(const World*,double *out,int max);
/* Peak sliding-power sample per loaded hull corner during the last world_step.
   car, corner (hull zone), world xyz, slip speed m/s, normal force N. Non-consuming. */
int world_scrapes(const World*,double *out,int max);
double world_ground(const World*,double x,double z);
/* Zero on success, -1 invalid data, -2 unsupported, -3 singular geometry. */
/* Installed clamp and sliding threshold are in N. {-1, -1} selects the four-column estimate. */
int car_measure_installed(const double *spec,const double joints[][4],const double clamps[][2],double *out);
int car_measure(const double *spec,const double joints[][4],double *out);
/* The wind tunnel: holds the car over a moving belt for dt seconds and averages what tunnel.def names. in: speed along the car at the start
   and at the end of dt, side wind (positive from the left), all m/s; 1 to stand on blocks instead of the springs; ride height front, rear in m.
   Returns the number of doubles, or -1 for bad arguments or a world with a road, which the belt cannot replace. */
int car_tunnel(World*,int car,const double in[6],double dt,double *out);
int car_air(World*,int car,double *out,int most); /* rows of 10: kind, holder, force, moment, pressure coefficient, open */
/* The air around a shape on a grid, for the smoke. size: cells along x, y, z, all even; solid: (y*x_cells+x)*z_cells+z, 0 air, 1 body, 2.. the
   wheels; yaw: rad, positive when the wind comes from the left; wheel: centre and radius in cells, one row of four each; steps on the coarse
   grid, before reading and while reading; threads: 0 lets the machine decide. out: 5 fields of all cells: velocity over the speed of the
   wind (3), pressure over the ram pressure, swing of the velocity over the wind. force: for body and wheels over ram pressure, in cells^2.
   Returns 1, 0 when the flow blew up, -1 for bad arguments. */
int air_flow(const int size[3],const unsigned char *solid,double yaw,const double *wheel,int wheels,const int steps[3],int threads,float *out,double *force);
/* p: pitch m, pitch diameter m, thread friction, bearing friction radius m,
   bearing friction, axial stiffness N/m, proof load N, stripping load N.
   Loosen returns residual clamp N for sliding distance m per cycle. */
double bolt_clamp(const double p[8],double turns_past_seat);
double bolt_torque(const double p[8],double clamp);
double bolt_loosen(const double p[8],double clamp,double transverse_slip,double cycles);
#if defined(__GNUC__)
#pragma GCC visibility pop
#endif
#ifdef __cplusplus
}
#endif
