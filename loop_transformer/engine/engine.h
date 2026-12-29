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
long world_save(const World*,unsigned char *out,long room);   // bytes needed; writes only if out has room
int world_load(World*,const unsigned char *data,long size);   // 0, -1 not such bytes, -2 another road
void world_assign(World *to,const World *from);
/* car_add returns a stable id, -1 invalid spec, -2 incompatible link lengths. */
int car_add(World*,const double *spec,double s,double y,double speed);
int cars_ahead(const World*,int n,const double *specs,const double *s);          /* works out n new cars side by side, so that car_add() finds them ready. It gives the same without */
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
/* The same in one row of n numbers: replaced, links, kg of fuel burnt since the specification was made, height above the sea in m, count, the specification, the rows.
   car_refit_ahead() works at it for so many of its 8000 steps, while the old car goes on, and returns how many are left. car_refit_whole() does the refit;
   when it was worked out ahead from the same car it takes next to no time, and the result is the same either way. */
int car_refit_ahead(World*,int car,const double *row,int n,int steps);
int car_refit_whole(World*,int car,const double *row,int n);
void car_remove(World*,int car);
/* Optional installed bracket rates in N/m, FL FR RL RR. */
int car_mount_rates(World*,int car,const double rates[4]);
/* in[3] selects reverse (-1), automatic (0), or a forward gear (1..7).
   Direction changes engage below 0.75 m/s. Inputs 4..7 are local water depths in m. */
void car_input(World*,int car,const double in[8]);
void car_joint(World*,int car,int joint,const double state[4]);
/* The air of the day at height zero of the world (sea level): K, Pa, share of the vapour it can hold. New worlds have 20 C, 101325 Pa and one half. Returns 0 or -1. */
int world_air(World*,double kelvin,double pascal,double humidity);
void world_step(World*,double dt);
/* Upright COM world xyz, upright quaternion wxyz, detached wheel flag. Four rows of 8. */
/* What the drive has put the parts through since the car was added, as ageing.def names it. Not reset by reading. */
int car_ageing(const World*,int car,double *out);
double age_filter(double cake);
double age_blend(double a,double b,double share);
double age_boil(double dry,double wet,double water);
int car_uprights(const World*,int car,double *out);
int car_state(const World*,int car,double *out);
/* [4 corners][inner, centre, outer][surface Celsius, fraction worn]. */
int car_tread_bands(const World*,int car,double *out);
int car_grip(const World*,int car,double *out);   // 4 rows of 6, see World.car_grip
/* Four fitted treads, 24 sectors of [wheel phase in radians, local loss in m]. */
int car_tread_marks(const World*,int car,double *out);
int car_joints(World*,int car,double *out);
/* Independent read-and-clear of signed axial min/max (tension positive), peak shear; N per joint. */
int car_joint_loads(World*,int car,double *out);
/* Read and clear both intervals together. Rows: peak N, slip m, separated, axial min/max N, shear max N. */
int car_joint_feedback(World*,int car,double *out);
/* Optional measured total clamp and faying-face breakaway, N. Call after car_joint. */
int car_joint_clamp(World*,int car,int joint,double preload,double transverse);
/* The parts and screws of a car. Ten tables, one row after the other, laid out by hold_piece, hold_screw, hold_tie, hold_shape, hold_push, hold_row,
   hold_seat, hold_knob, hold_machine and hold_stack.def, and how many rows each has. Everything starts at rest at its place. Returns 0, or -1 for bad data. */
int car_hold(World*,int car,const double *const tables[10],const int counts[10]);
/* Their state: per screw turns, clamp N, soundness, share of fatigue life, flattened m, share of the flattening done; per part hold_state.def; per knob the turns
   that it has drifted. Each may be NULL. Returns the number of parts. */
/* What a joint has besides its screws, after its parts have aged. */
int car_seat(World*,int car,int joint,const double seat[4]);
/* On the bench: lets loads work on the joints as one window of the drive does. Six columns for each joint: peak (N), slip (m), whether it parts,
   lowest and highest pull along the screws and shear (N). */
int car_work(World*,int car,const double *loads,double seconds);
int car_held(const World*,int car,double *screws,double *parts,double *knobs);
int car_holds(const World*,int car,int out[3]);   // how many screws, parts and knobs that has; returns the parts
int car_moving(const World*,int car,double* out,int most);    // eight numbers for each part that is not in its place, see holding.cpp
int car_ties(const World*,int car,double* out,int most);      // six numbers for each hinge pin, latch, seal, strap and hose, see holding.cpp
/* One joint from its rows and screws (hold_row, hold_screw, hold_seat.def). each: per row whether it holds, stiffness factor, play, bending and parting load, clamp.
   out: stiffness factor, play m, loads at which it bends and parts, clamp and friction limit N. */
int joint_state(const double *rows,int n,const double *screws,int m,const double seat[4],double *each,double out[6]);
int screw_turn(double *screw,double turns);
double screw_gives(const double *screw,const double *other,double before);      /* N that a screw beside it on the same gasket loses once this one has gained clamp over `before` */
/* ---- the car standing in the garage (engine/bench.cpp): the same screws, parts and solver, no drive ----
   Places are those of the car as built, in m; forces N, moments N m, angles rad. Every call returns -1 for bad input. */
/* Pull at screw i with a moment, on (above 0) or back, over at most `most` rad: it goes as far as the moment beats friction, lead and lock. out: angle that it
   turned, moment that now resists turning on, and turning back, clamp N, turns in its thread, soundness (1 new, 0 broken). Returns 1 if its state changed. */
int car_screw_torque(World*,int car,int screw,double moment,double most,double out[6]);
/* Put a screw into its hole, `turns` in the thread, with its soundness and used share of life; turns 0 takes it out. out: how far the hole of the part is off sideways, m, the
   angle between both, rad, and how far the part stands off, m. Returns 1 and does nothing if the shank does not go through or does not reach the thread. */
int car_screw_set(World*,int car,int screw,double turns,double good,double used,double lean,double out[3]);   /* lean: rad of the screw against its hole when it bites */
/* Hand `grip` (0 to 3) pulls at a part: force at the place `at` of the part, and moment, in the axes of the car. That stays until the next call; part -1 lets go. */
int bench_grip(World*,int car,int grip,int part,const double force[3],const double moment[3],const double at[3]);
/* Let time pass: parts that hands move, that hang loose or that fall follow the solver; gravity points against `up`; `floor` is the height of the ground.
   Returns how many parts move, 0 when all stands still, which costs nothing. */
int car_bench(World*,int car,double seconds,const double up[3],double floor);
/* A part comes to the car, let go at this pose off its place (m, rotation vector), or is taken away. Pins that stand before their hole go in; cables hang open. */
int car_part_place(World*,int car,int part,const double moved[3],const double turned[3]);
int car_part_take(World*,int car,int part);
/* Undo (on 0) or fasten (1) by hand the strap and the cables that tie a part to its neighbours. Returns how many; one that does not reach stays open. */
int car_part_hook(World*,int car,int part,int on);
/* May a part go this way? out: m until it meets another part, at most `most`, and how many screws and pins hold it. Returns the part in the way, or -2 for none. */
int car_part_way(World*,int car,int part,const double way[3],double most,double out[2]);
double screw_turns_for(const double *screw,double clamp);
/* A person at the wheel. in: push on the steering wheel, -1 to 1 of what two arms can do, right positive; throttle; brake. Until the next call with a
   null pointer the wheel turns as the arms move it, and input[0..2] of car_input is not used. */
int car_hands(World*,int car,const double in[4]);
/* A foot on the clutch: how far it holds the pedal down, 0 to 1, until the next call. The pedal follows as fast as a foot moves. The gearbox works
   the clutch by itself to pull away and to shift, and opens it before the wheels can pull the crank below half its idle. */
int car_clutch(World*,int car,double pedal);
/* A finger on the starter button: 1 while it is held, until the next call. The starter turns the engine as fast as battery, cables and starter can. */
int car_starter(World*,int car,int held);
/* What such a person feels (feel.def), since the last call. The first call starts it. */
int car_feel(World*,int car,double *out);
int world_events(World*,double *out,int max);
/* car, joint or 1000 plus the row of a part, world position xyz, orientation wxyz, velocity xyz, and for a part where on the car its middle was; 15 doubles per row. */
int world_loose(const World*,double *out,int max);
int world_passed(World*,int car,double *engine,int *pairs,int max);   /* for checks: see world.cpp */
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
