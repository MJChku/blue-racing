# Engine, car and garage

The physics engine is the laws of nature, written in C++. It knows matter, forces, heat and fluids. It has never heard of a car.
A car is data: bodies, materials and connections that obey those laws, like anything else put into the world.

Tuning is mechanical work. A person or an agent removes parts, fits parts and turns screws. The assembly works out what
the car has become. The engine simulates that car. No setting feeds a performance number directly.

    garage.js  -- operations -->  assembly.py  -- car spec, joint state -->  car (C++)  -- state -->  arena.py, view.js
                                                                   | builds objects from
                                                             physics (C++): the laws
                                       ^------------ joint loads and vibration -------------'

| Layer | Files | Owns |
| --- | --- | --- |
| Laws | `physics/*.hpp`, `physics/*.cpp`, `physics/test_laws.cpp` | the physical laws, state of matter, time stepping, conservation ledger |
| Car | `engine/*.cpp`, `engine/engine.h`, `engine/spec.def`, `engine/joints.def`, `engine/__init__.py` | turns a car spec into bodies, materials and connections; reads the result |
| Assembly | `assembly.py`, `parts/*.py` | parts, every fastener, adjusters, conversion to a car spec |
| Garage | `race/garage.js`, `race/garage.css`, `race/partmesh.js` | 3D workshop and tools |
| Race | `arena.py`, `driver_policy.py`, `race_server.py` | rooms, drivers, protocol |

## Rules

- SI units, except where a field name says otherwise. Doubles throughout. Deterministic: the same inputs give the same bits on one machine.
- Python standard library and numpy only. Browser: the bundled `race/assets/three.js` only, no network, and the page CSP
  is `default-src 'self'` (no eval, no inline script).
- C++17 with the standard library only, no warnings with `-Wall -Wextra`. The boundary to Python is a plain `extern "C"` interface. It must build with Apple clang on arm64 and gcc or clang on
  Linux x86-64. `engine/__init__.py` builds the library with `c++ -std=c++17 -O3` into `.cache/engine/` the first time, keyed by a hash of the
  sources and build flags. Linux x86-64 prefers clang++ when available. Set `CXX` to select another compiler. The binding explains `xcode-select --install` when no compiler exists. No `-ffast-math`, no `-march=native`.
- The driver's camera picture (`race/scene.js`) must not change; the model was calibrated on it.
- Physical parameters come from geometry, materials and part data. Where a number is an estimate, say so beside it.
- Plain code, short comments, no invented claims. Match the repository's compact style.

## Axes

Car space: +X left, +Y up, +Z forward, right-handed. Origin on the ground plane, midway between the axles, on the centre line.
Design wheelbase 2.80 m, tracks 1.70 m in front and 1.66 m behind, loaded wheel radius .343 m, body 2.00 m wide, 4.60 m long and 1.19 m high (`parts/geometry.py`).
So the front left wheel centre is (.85, .343, 1.40).
Model position = car position + (0, .041, .0865).
Corner order everywhere: FL, FR, RL, RR. The car model's own origin differs in Z; the view applies the offset.
World space: +X east, +Y up, +Z south. Track coordinates: `s` along the centre line, `y` to the right of it. `yaw` is right positive,
relative to the track heading.

## Laws

`physics/` is a general library. Nothing in it may name or assume a car, wheel, tyre, brake, road or gearbox. Someone could use it to simulate a crane, a clock or a kettle.
Every law is one small, documented function or class: the equation, its source, its units and its range of validity. Behaviour that people usually script, such as grip limits,
fade, load transfer, slides, bolts working loose or engines overheating, must come out of these laws.

| Field | Laws |
| --- | --- |
| Motion | Newton's second and third laws, Newton-Euler rotation with a full inertia tensor, gyroscopic torque, universal gravitation near a surface, work and power |
| Conservation | A ledger of momentum, angular momentum and energy. Lost mechanical energy must reappear as heat, deformation or sound, never vanish |
| Contact | Hertz contact pressure, non-penetration, Poisson/Newton restitution, Coulomb static and sliding friction with Stribeck transition, rolling resistance from hysteresis |
| Matter | Hooke's law, thermal expansion, yield, plastic flow, hardening, fracture, Miner fatigue. Materials are data: density, moduli, strengths, heat capacity, conductivity, friction pairs |
| Elastic parts | Rods, beams, torsion bars and coil springs from shape and shear modulus; viscous damping through orifices |
| Threads | The helix as an inclined plane: torque to preload, friction angle, self-loosening under transverse slip, stripping |
| Rubber | Adhesion and hysteresis friction with pressure, speed and temperature dependence; a brush of elastic bristles over a contact patch, so combined slip and the friction peak emerge |
| Heat | First and second laws, Fourier conduction, Newton convection from Nusselt correlations, Stefan-Boltzmann radiation, friction heat shared by effusivity |
| Fluids | Ideal gas law, compressible orifice flow with choking, Bernoulli, drag and lift from density and dynamic pressure, Reynolds number, wakes, hydraulic pressure and bulk modulus, boiling |
| Combustion | Fuel heating value, stoichiometry, air mass flow, cycle efficiency from compression ratio, knock limit from temperature and pressure |
| Rotation | Shafts, gears and clutches as constraints and friction contacts that conserve power except for their losses |

The world holds generic entities: rigid bodies with shapes and materials, connections (elastic, viscous, friction, geared, threaded), rotors, gas volumes, liquid lines, heat nodes and a medium (air with
temperature, pressure and wind). One integrator advances all of them. It has a fixed internal step (about 2-4 kHz) chosen for the stiffest legal connection, carries the remainder of any `dt`, and is implicit where stiffness needs it.
Hot loops may use data-oriented arrays and closed-form reductions of a law, when a test shows that they agree with the full form.

`physics/test_laws.cpp` checks each law on simple objects against closed-form results: free fall, projectile with drag, pendulum period, torque-free rotation and the Dzhanibekov flip, Kepler-free sliding block on a slope at its friction angle, billiard impacts,
Hertz indentation, spring and beam frequencies, bolt torque against preload, cooling curves, gas compression, choked flow, terminal velocity, a gear train, and an energy and momentum balance over a mixed scene.

## Car

`engine/` builds a car out of those entities and contains no law of its own. If the car needs a new effect, the law goes into `physics/`.

- The chassis, uprights, wheels and engine are rigid bodies. Each corner has five links between chassis and upright (lower front, lower rear, upper front, upper rear, tie rod)
  with real hard points and lengths. Camber, caster, toe, scrub, bump steer, roll centre, anti-dive and ride height are results, never inputs.
- Coilovers, bump stops, dampers and anti-roll bars are elastic and viscous connections. Links and mounts have stiffness, damping, free play, a slip limit and a strength. Past its strength a joint separates and the part leaves as a free body.
- Tyres are gas volumes in an elastic carcass with rubber on a contact patch and heat nodes for tread, carcass and gas. Brakes are liquid lines, pistons, friction pairs and heat nodes. The engine is combustion, gas volumes, rotors and heat nodes.
  The gearbox, clutch, differential and drive shafts are rotors and constraints. Wings are surfaces in a medium, with ground effect and wakes.
- The hull hits the ground, guard rails (posts and a beam that yields) and other cars. It deforms permanently. Cars can lift off, roll over and land on their roof.
  Each 2 m rail span tears when the two straight segments from its moving supports through a loaded point exceed 2.4 m in total. This estimates 20% elongation, includes elastic displacement and retains a tear after unloading.
- Control units (ABS, traction control, stability control, gear shifts) are software. They read sensors and move valves, brakes or the throttle.
- Ground: the height of the centre line profile plus roughness repeatable in s and y, kerb profile and grass, each a material. Each wheel samples a contact patch, not one point.

The fields of `spec.def` keep their names. Where a field is an empirical figure (such as `tyre_mu` or `pad_mu`), the car layer uses it to set the material data of the law.

### Interface (`engine/engine.h`, plain C)

    World *world_new(const double *track, int stations, double step);   // 5 per station: x, z, height, bend, reserved
    World *world_new_course(const double *track, int stations, double step, const double *surface);
    // surface supplies racing-line offset (m) and signed crossfall (rise/run) per station.
    World *world_new_road(const double *track, int stations, double step, const double *surface, const double *width);
    // width supplies half the tarmac, left rail, right rail and concrete lane (m) per station, linear in between.
    // NULL is a 12 m road with rails at 10 m. A rail's normal follows its local direction, not that of the road.
    void   world_free(World*);   World *world_copy(const World*);        // independent copy, used for forecasts
    void   world_assign(World *to, const World *from);                   // reuse memory; same car count
    int    car_add(World*, const double *spec, double s, double y, double speed);   // settles at ride height, wheels at speed
    void   car_respec(World*, int car, const double *spec);              // pit work: same pose, new parts
    int    car_adjust(World*, int car, const double *spec);              // what loose screws change on the move; motion, masses and hard points stay
    void   car_remove(World*, int car);                                 // stops simulating it
    void   car_input(World*, int car, const double in[8]);               // steer rad at the road wheel, throttle, brake, gear request (0 = automatic), water depth FL, FR, RL, RR in metres
    void   car_joint(World*, int car, int joint, const double state[4]); // stiffness factor, free play m, load that bends the bolts N, strength N
    void   world_step(World*, double dt);
    int    car_state(const World*, int car, double *out);                // fields from state.def
    int    car_joints(World*, int car, double *out);                     // per joint: peak load N, vibration (sum of slip), separated 0/1; reading clears peaks
    int    world_events(World*, double *out, int max);                   // contacts: car, other (-1 rail, -2 ground), closing speed, impulse, point xyz
    double world_ground(const World*, double x, double z);
    int    car_tunnel(World*, int car, const double in[6], double dt, double *out);   // engine/tunnel.cpp, fields from tunnel.def
    // Holds the car over a belt for dt and blows at it. in: air speed at the start and end, side wind from the left (m/s), 1 for blocks, ride height front and rear (m).
    // Only in a world without a track. It calls the same step as a race: springs, joints and Car::aero are the same.
    int    air_flow(const int size[3], const unsigned char *solid, double yaw, const double *wheel, int wheels, const int steps[3], int threads, float *out, double *force);
    // engine/airflow.cpp: the air around cells (y, x, z; 0 air, 1 body, 2.. wheels) on physics/lattice.hpp. out: velocity (3), pressure coefficient, swing. For pictures only.

`spec.def`, `state.def` and `joints.def` hold `X(name, count)` lines. C includes them. Python reads them with a regular expression, so there is one source of truth.
`engine/__init__.py` exposes `World` with methods of the same names, `SPEC`, `STATE`, `JOINTS`, `pack(dict)->array`, `unpack(array)->dict`.
`engine/reference.py` holds `reference() -> dict`, a complete plausible spec used by engine tests before the assembly exists.

Budget: 6 cars for 60 s of racing in under 6 s on one core, and a copy of a 6-car world in under 50 microseconds.

### Car tests (`engine/test_engine.py`, under 60 s, run in parallel processes)

The law tests, then static wheel loads
against hand-calculated moments, ride height against spring rate, camber and toe curves against a separate kinematic solve,
acceleration, braking distance, skid pad, top speed against the power and drag balance, loose and removed joints, repeatability, copy independence.

## Assembly

`parts/` is the catalogue of a mid-engined car. Every part that comes off in a real workshop at this level is listed, down to every screw, nut, bolt, clip and shim. About 150-300 kinds of part
and 600 or more individual fasteners. Each fastener is its own object: a wheel has its own nuts and a sump has its own bolts.

    catalogue() -> {
      parts:     [{id, name, group, mass, parent, pos[3], rot[3], mesh, explode[3], needs[], fasteners[], variants[], default}],
      variants:  [{id, name, mass, note, data{}}],
      fasteners: [{id, name, part, onto, pos[3], axis[3], thread, pitch, diameter, grade, head, size, length, turns, torque, clampPerTurn, nut, yield, lock, joint}],
      adjusters: [{id, name, part, pos[3], axis[3], kind, unit, min, max, step, default, lock}],
      tools:     [{id, name, heads[], sizes[], maxTorque, reads}],
      groups:    [{id, name}] }

- `pos`, `rot` (Euler XYZ, radians) are car space for the fitted part. `axis` points out of the head, away from the joint.
- `mesh` is `{glb:[node names]}` for a panel in `race/assets/car.glb`, or `{shape, ...sizes}` drawn by `partmesh.js`. Shapes: box, tube, rod, disc, ring, plate, gear, shaft, spring, damper,
  arm, upright, caliper, pad, block, head, turbo, pipe, radiator, wing, tyre, rim, hose, tank, battery, bearing, belt, housing, bracket.
- `needs`: parts that must be fitted before this one goes on. Removing needs the reverse, and every fastener of the part out.
- `kind` of adjuster: `thread` (turns), `click`, `hole` (discrete), `shim` (thickness), `pressure`, `fill`, `map` (engine computer).
- `lock` names the lock nut or screw that must be loose to move the adjuster. Left loose, the adjuster drifts in use.

A fastener is a physical object. Turning it runs the thread down, seats it, then stretches it: clamp rises by `clampPerTurn`,
torque is `nut * diameter * clamp`. Past `yield` it stretches permanently and loses clamp; further, it breaks. The clamp of all fasteners in a `joint` gives that joint's stiffness, slip limit,
free play and strength. In use, slip under vibration unwinds fasteners with no thread lock (a Junker-type model). A fastener that leaves its thread is lost.

    class Assembly:
      Assembly(saved=None)                         # default is a complete, correctly tightened car
      state() -> {parts:{id:{on,variant,wear}}, screws:{id:[turns,clamp,torque,condition]}, adjusters:{id:value}}
      act(op) -> {changed:{same shape, only differences}, torque?, click?, message?}   # raises ValueError with a plain reason
          {op:'turn', id, tool, turns}     {op:'torque', id, tool, target}      {op:'remove'|'fit', id, variant?}
          {op:'adjust', id, value}         {op:'service', scope:'all'|part id}  {op:'reset'}
      spec() -> dict for engine.pack            joints() -> {joint: [stiffness factor, play, slip limit, strength]}
      wear(loads, seconds) -> changed joints    # called at about 5 Hz with the engine's joint loads
      inspect() -> {ready, problems[], sheet{}}  # corner weights, ride heights, camber, caster, toe, wheel rates, total mass, brake bias, ...
      save() -> JSON-safe dict, only differences from the default

The car can start with faults. It cannot start without the parts it needs to roll and steer; `problems` says which are missing. `sheet` values must be measured from geometry, by the same mechanics
the engine uses, not copied from adjusters.

As built: `joints()` keys look like `link_in.4`, and `joint_array()` gives the engine's order. Use `installed_joints()` for the garage sheet, driver trials and race. Each fitted clamped joint includes preload and transverse breakaway force in newtons after the four structural values. Legacy four-value rows still work for open joints and joints without clamped faces.
`fit` and `remove` also take a screw id. Downforce is positive, `rack_per_rad` is negative with the rack ahead of the axle, `ratio[0]` is the signed reverse ratio and `arb_rate` is the rate at the coilovers.

- Placement: `parts/solids.py` holds the same shapes as `partmesh.js` as signed distances, so change both together. On the first
  `catalogue()` call `parts/placing.py` gives a part a drawn boss wherever one of its screws would miss its metal, and seats every head on the
  surface it clamps. The tests require 18 mm of free room in front of each head, past everything fitted before it, and that the shank meets
  both parts. Lock nuts and perch rings are left out: a spanner reaches them from the side.
- Shapes marked `extra` in a group are drawn but do not count towards the part's size and balance.
- `piston_area` is one bank of a caliper. Line pressure on it presses each of the two pads, and the disc has two rubbing faces, so the brake torque is `2 mu p A r`.
  The engine does the doubling; the assembly must not.
- `ready` says only that the car can move: every joint from the wheels, the engine and the steering to the tub must carry the standing car with the fasteners that hold
  (`unsupported()`, forces shared by least squares). Rubber engine mounts take no moment, so at least three must hold. A head that does not hold cranking compression refuses too. Finger tight only warns.
- `wear()` takes 3 or 6 numbers per joint: peak N, slip m, separated, then lowest axial, highest axial (positive pulls the faces apart) and highest shear in N.
  Clamp on the faces falls by 80 % of the axial load; shear beyond their friction slides them and unwinds the screws. The bolt feels the other 20 %, or everything once the faces part;
  that swing uses up fatigue life (VDI 2230 limit, Miner sum) at an assumed 4 cycles per second. `state().fatigue` lists the share used per screw; `inspect` and `service` replace from half, and at 1 the screw breaks.
  With screws missing the load acts beside those that are left, and `phys::worst_share` says how much harder it pulls at the worst of them (Shigley's eccentric bolt group).
- `mount_rate` is the mean of the four engine mounts while the field has one place. With `X(mount_rate,4)` the assembly sends front left, front right, rear left, rear right, and `X(mount_pos,12)` where they stand.
- Gear teeth pit in about 60 h; a magnesium case or thin oil shortens that. `battery_minutes` in the sheet is how long the car runs without its alternator.

### Inside the engine

A part record may carry `sub`, the stage of the work it belongs to, and `carrier`, the part it stays mounted on when that comes off: a head comes off with its valves. Such a part is then off the car with `kit: true`, and it comes back with its carrier. A new carrier comes bare. The list of `parts` is an order in which everything can be fitted.

Factory parts have their drawing sizes. A part that is fitted new has its own, drawn from the garage's seed, the part and its `serial`, which are saved. Only `measure` tells what they are. An adjuster with `bare` is a graded part, such as a lash shim: it can only be changed while nothing stands on it. The crew measures and chooses these itself. With `oneway` the setting only goes up: metal is filed or ground off.

The bolts of a cylinder head share one gasket. `turn` and `torque` on one of them can take clamp from the others, so `changed.screws` may hold up to ten. They are done in rounds until the last one moves nothing; the crew, the garage page and `garage_agent.py` do that themselves.

`valve_hit_rpm` and `valve_burn` in spec.def carry what can go wrong while driving, `valve_bent` and `valve_burnt` in state.def what did. `ring_scuff`, `rod_open_rpm` and `rod_break_rpm` do the same for rings and rods, with `ring_scored` and `rod_failed`, and `bearing_wear` and `bearing_dry` for the 13 crankshaft bearings, with `bearing_worn`. `damage()` takes these five as optional keys; without them it blames the valves for health lost at normal temperatures.

### What holds the parts while driving

The engine owns every part and screw of a car. `World.car_hold(i, tables)` hands them over once, `Assembly.tables()` in `slack.py` makes the ten tables: parts, screws, ties (hinge pins, straps, cables and the nut that holds them, seals between door and frame), shapes, pushes, patches of skin, rows of screws, seats of joints, adjuster threads, moving masses. Their columns are the `hold_*.def` files. No table says what may happen to a part. The names stay in Python: the engine knows numbers of parts only.

`engine/holding.cpp` feeds the law `physics/holding.hpp` in every step (.5 ms) with the acceleration of the six bodies that parts are screwed to: shell, four wheel carriers, engine. Each screw feels what the drive does to its part.

- **Tight** parts cost next to nothing. A bound for each part says from which acceleration on its friction could give way, and only then it is worked out exactly. Every .4 s the shake of that time turns, tires and settles the screws.
- **Moving** parts have at least one screw whose faces slide, or none at all. They are bodies of their own with six degrees of freedom. Screws, pins, ropes, seals and contacts act on them in one implicit system together with the body they hang on.
- What a loose part, a blow or a contact does to a tight one is handed on through its screws to its host in the same step: `press(part, force, moment)` puts a load on, `bear()` passes it from the outermost part inwards. The screws of every part on the way feel it.
- **Lost** parts leave the car at their speed and lie on the road.

The step from tight to moving keeps place, clamp and energy: `test_holding switching`. `World.car_held(i)` reads back screws, parts and threads, `Assembly.take()` books them on the car. `board()` hands a car over; a car that was put into the world by hand needs it as well.

`Assembly.seals()` lists up to 24 seals with slack screws for `spec()`. They still pass through Python and go to the engine with the holes in covers and pipes in a later step, as do the own loads of parts (`loads` in slack.py).

A part without own screws is held by the screws that clamp it between others, or by its fit: `hold_stack.def` says what sits on what, `fits` in `hold_piece.def` what stays by itself, and `Holding::find_pinches` finds the rest.

### The car in the garage

The same state and the same solver without a race. Nothing here knows which part it is, and nothing is a shortcut. All in `engine/bench.cpp`, with these methods of `World`:

| Call | What it does |
| --- | --- |
| `screw_torque(car, screw, moment, most)` | Turns with a torque in N m, by at most `most` radians. Returns the angle it went, what resists going on and going back, clamp, turns and soundness. The clamp is for the program, the player should not see it |
| `screw_set(car, screw, turns, good, used, lean)` | Puts a screw into its hole or takes it out. One that leans too far as it bites is crossed. Returns how far it sits sideways, leans and stands off, and 1 if it does not go in |
| `grip(car, hand, part, force, moment, at)` | Up to four hands, each with a force and a moment on a part at a point. They stay until changed |
| `bench(car, seconds, up, floor)` | Lets time pass with the car on its wheels or a lift. Returns how many parts move. At rest it costs nothing |
| `part_place(car, part, moved, turned)`, `part_take(car, part)` | Holds a part at a place, takes it off. `part_take` refuses while screws clamp it |
| `part_hook(car, part, on)` | Hangs in or takes off its plugs and small hoses. Straps and cables with a nut have their own screws |
| `part_way(car, part, way, most)` | How far it can go in a direction, how many holds it still has and which part is in the way. The boxes are coarse, so 1 to 2 cm |

`engine/shop.hpp` gives other C++ of the garage the same screws and parts without a way through Python: read a screw, `turn` it, let it `bite`, put oil or a lock on it, take a `fresh` one, `take` and `put` parts. None of these lets time pass. Each screw has a `mark` that grows with every change.

The state of a screw is the end of `hold_screw.def`: turns, clamp, soundness, fatigue, flattening; share of its lock, friction over that as delivered, lean of a crossed thread, share of its thread, and the most that its gasket has borne. `Assembly.turned(world, car)` reads it into the car after work, `take` after a drive.

### Wear and service

`engine/ageing.cpp` adds up what a drive puts the parts through, every 16 ms: heat (Arrhenius), turns, slide, load cycles, fuel, air. The sums are listed in `ageing.def` and read with `car_ageing`. They only observe. The water that brake fluid takes up reaches the engine as `fluid_water`, and `engine/brakes.cpp` lets the fluid boil.

`wear.py` turns the sums into shares of life. `LIVES` holds each kind's life, renewal point, end and symptom; `age(use)` applies them. A worn part changes the numbers in `spec()`, its joint (play), or a seal row (leak). `Room.wear_out` calls this at most every five seconds. The engine gets a new spec by `car_adjust` only when a part passes a quarter of its life (rubber: a tenth) or ends, and at most every 30 s for what has only aged. Oil films are solved again one bearing per tick (`film_work`). So a fresh car drives its first lap as if nothing aged. `settle()` books the rest after the drive.

`AGEING` (`SLIPSTREAM_AGEING`, 10) is the only factor on the pace; 1 is real. Tread, pads, disc thickness and the hardening of rubber always run at the real rate. The scatter of 15 % in life belongs to a part (seed, id, serial); there are no dice while driving.

The saved car carries `km`, `hours`, `fitted_at` (km and hours when each part went on), `aged` (fluids, rubber, disc cracks, metal in the oil, battery) and `book`, one entry per visit with who did it. `state()['log']` is what the page and the agent read. The operation `flush` renews a fluid. `drive` with `counts` books the wear of a test drive on the car itself.

### Damage, repair and builds

`damage(report)` is called once after a race or crash, with totals; its docstring lists the keys (joints, damage, impacts, dents, wear, burst, pad_wear, disc_wear, disc_temp, coolant_temp, oil_temp,
engine_health, fuel). Without `joints` it uses what `wear()` collected. Crash energy goes to the parts nearest the hit; an overloaded joint bends or breaks its weakest member: bolts or bracket, and a link tube in tension.
Suspension links bend in the engine only. `link_tube` sends every rod's outer radius, wall, Young's modulus and yield stress, and a joint's stiffness and slip limit are those of its end hardware. The joint's strength still
includes the tube's tearing load, as the engine has none for tension. `damage()` takes `link_shortening` (the whole loss since the rod was straight, so repeating it changes nothing) and `link_fractured`. `rim_crush` takes the lasting dent per rim from `rim_crush_m`; it is kept as `dent` in m, the deepest counts, and 20 mm or more ruins the rim. The spec has no field for it, so the next race starts with a round rim in the engine while the garage shows the dent until it is repaired. The pit crew changes a dented rim as a complete wheel. The link loss is kept once,
as `harm.length` below zero in m, and goes back as `link_set`; `link_len` is the straight adjusted length. Old saves used the same record. When a tube tears at its kink the engine opens `link_out` at a load below the joint's strength,
which is how `wear()` knows that the screws are whole. A car may start on a bent link up to 6 degrees of toe at any wheel, and while the rod still carries twice the wheel load (once for the tie rod). A room renews one with `car_respec(..., links=[5*corner+i])`.
A damaged part has `damage: {kind, amount, text, ...}` in `state()`; kinds are bent, cracked, broken, burst, blown, scored, lost, repaired. `spec()` and `joints()` follow from it.

`pad_wear` and `disc_wear` are metres per face, as in `state.def`. New pads have 11 mm, an iron disc 1 mm and a ceramic one .5 mm per face to lose.

- `{op:'fit', id, variant?, new?}` puts the old part back as it was; `new:true`, another variant, or a lost part gives a fresh one.
- `{op:'repair', id}` straightens steel or patches carbon with the part off the car (tub and subframes on it). It stays weaker than new.
- `{op:'service', scope, limit?, variants?, adjusters?, crew?, record?}`: scope is 'all', a group, a part or a list. Also returns `work:[{part, text, seconds}]`, `seconds` for the whole job, and `ops` if recorded.
- `{op:'build', id}` turns the car into a build from `builds.py` the same way. `catalogue().builds` lists them as `{id, name, note, cost}`; `cost` is a list of sentences on what the build costs in tyres, fuel, brakes and driving. `track` and `qualifying` read their parts and settings from `engine/track_setup.json` and `engine/qualifying_setup.json`.
- A loose, tight or stretched problem in `inspect().problems` also carries `effect` where it is known: what these screws do on track, as measured in SCREWS.md and over full laps. `text` is unchanged.

## Garage protocol

`GET /parts` returns the catalogue. `POST /garage` with `{owner, op, ...}` is one request of the page or of an agent; op `state` returns the car as eyes see it. The operations of `act` are refused: work on the car is `hands`, below. Tests may name those they need with `crew`.
An owner can keep up to 20 builds of their own, stored beside the car in `<owner file>.builds`:
- `{op:'keep', name}` saves the parts and settings of the car as it stands, `{op:'drop', name}` deletes them. Both return `mine`, the names; so does `state`.
- `{op:'plan', id}` or `{op:'plan', own:name}` returns the parts to change and the settings to make, as a list of work. Nothing builds a car but the hands.

`GET /parts` is sent with gzip and an ETag; the browser asks again on each visit and gets 304 while the program is the same.

**Air.** `air` in spec.def holds up to 80 pieces of skin, wings, ducts and floor, each only with place, directions, size, thickness, roughness, the part it belongs to and the surface under which the engine reports it (`parts/air.py` writes them from the shapes). `Car::aero` sends them all through `physics/panel.hpp` and `physics/hull.hpp`, which know no part names; `Car::piece_air` does it for each piece, also for one that has moved, turned or has its own speed. The fastenings of a part get this load as signals: outwards and along it for every piece, and for a region of the drawn skin also across it and as a moment about its middle. [LAWS-panel.md](../physics/LAWS-panel.md) has the functions and the laws.

**Wind tunnel.** Both operations work on a copy in a process of their own, two at a time at most, and change nothing on the car.
- `{op:'tunnel', speed, yaw, height, sweep}` takes km/h, degrees and mm; without `height` the car stands on its springs. `sweep` is `speed`, `yaw`, `height`, `all` or a list. The answer has `tunnel`: forces in N, `yaw_moment` in N m about the middle of the wheelbase, `cda` and `cla` in m², `parts`, `ride`, `lost`, `loosened` and `sweeps`.
- `{op:'flow', size, solid, wheels, yaw, cell}` takes the shape as the page draws it, cells as gzip in base64, and returns velocity, pressure and swing as signed bytes with `scales`. `race/tunnel.js` turns parts into cells, follows the smoke lines and colours the skin.

**Counts.** `Counted` in `garage.py` counts what is really done to a car: parts fitted and taken off, screws whose torque passes four fifths of the specified one, turns, measurements and settings, each for `you` and `agent`. Answers carry it as `steps`. It is saved beside the car in the same file and is not part of `Assembly.save()`, because races compare saves.

### The mechanic's hands

**State.** `engine/hands_work.cpp` holds a workshop: parts, screws and tools with place and mass, two hands with a grip of 17 numbers (five fingers in 15 bends, how far the thumb goes across, how far the fingers are spread), the body (place of the feet, heading, height, lean), the lift, and one clock, which is the working time of the car. `physics/grasp.hpp` has the shape of the hand, the closing of fingers on a surface, the arm of two bones, and distances to solids. A hand holds one tool, part, screw or the switch of the lift. A heavy part takes two hands; above 33 kg, or 18 kg in one hand, one person refuses.

**Screws.** There is one state for each screw, that of the engine. `work_bind` gives the solver a car on a bench of its own `World`, and the hands turn its screws through `engine/shop.hpp`. The hands have no law of the thread. A screw that goes in again is cleaned and oiled, and gets the lock that the manual asks for when its head sits.

**A crossed thread.** Who starts a screw holds it straight as well as he sees it: `leaning` is 1.5 degrees with open eyes and up to 7 degrees when the place is hidden. The engine decides what follows from the angle. The hand notices that the screw turns hard although its head is not down (`stiff`), or that all hold is suddenly gone (`slips`). The fingers can turn it back, because the way out runs in the groove that is already cut. When it has dropped out of the thread once, the hand knows the way of the hole and leans a third as much.

**Data.** The solver knows no part, screw or tool by name. A part is its solid (distance field and surface points from the drawing), its mass, what it needs and what goes through it. A screw is its place, axis, head, size, thread and the law of its material. A tool is its row in `race/shop/tools.json`: grip, lever, working end, clearance, largest torque, extensions.

**Steps.** `go look take socket set on turn pull fit put drop off lift shake measure adjust wait`. Each is one movement with limited speed, force and reach. The feet look for a place from which both shoulders reach; an elbow swings round the line from shoulder to wrist until both bones are clear of metal. If no elbow is, or legs, back or head would be in a part, he does not stand there, and the refusal names that part. He bends further than his balance allows only where he can lie on something, and takes a part that is too wide for his arms at its near edge, as far from its middle as his wrists carry (45 N m). If its ends are further apart than two arms reach, the hands hold it shoulder-wide over the edge or lie flat against it. Where he can neither stand nor kneel under a low car he fetches the roller board, sits down on it, lies back and pushes himself under; to get out he rolls to where the air over him is free. A tool goes on when size and head match and its solid has room, else the answer names what is in the way. `turn` pulls at the lever, stroke by stroke as far as there is room; the torque at the screw goes through the same law of thread and clamp as in a race. A part comes off along the first direction in which its surface leaves all metal round it, and only when no screw and no other part holds it. What is let go stays if something holds it up, and falls otherwise; what is held just above a surface is set down first. `shake` takes hold of a part, shakes it where it is and lets go. After `turn` the answer has the angle that the screw really made (`went`), and how much of it went with less than a tenth of the torque (`easy`), in words of an arm: at once, a little further, lightly for two turns and then tight. A torque wrench takes only values on its scale. If the hands do not get somewhere only because one of them holds on, the answer names the hand and what it holds. `put` with `where:'tool'` sets a screw from the free hand into the socket or on the bit, and `on` starts it with the tool. A wheel off the ground turns with the tool above 4 N m plus what the other hand holds against it: 280 N times its distance from the axle. A ratchet that comes to the end of its room takes itself back. After a `turn` without a scale the answer has the pull as an arm feels it, to about a fifth.

**Page.** `{op:'hands', see, boxed, step | lead, quiet, speed, stop}`. `see` is the last picture the page has; the answer has the ones after it, a pose of 91 numbers and rows for what moved (`race/pose.js`). `step` starts a movement; `lead:{move, twist, way}` carries a drag of the mouse, a finger or a stick to the hand, in metres and radians. A person's clock runs while the page asks. The rows leave out how tight a screw is: the wrench clicks, and the ring at the screw shows how hard the arm pulls.
**Agent.** `{op:'hands', steps:[…]}` does a list in order and stops at the first step that fails; `{op:'hands', go_on:1}` waits for the rest. Answers are what hands and eyes notice (`spoken` in `mechanic.py`, `sight.py`). If the owner watches, the pictures run at the speed that the page chose, else as fast as the computer can. `around` says what lies where and what the hands hold. `order` with the id of a part brings it in a box, with `car` another car as delivered, and the old one goes with all work on it. Both come by the clock of the bay (`Load`, `unload` in `engine/hands_work.cpp`): the time that the work took plus `passed`, the time in which nobody worked. The step `{do:'wait', for:'delivery'}` lets `passed` run to the next delivery; the pictures of the work do not count it. The times of delivery are data, `parts/store.json`.

**Gone.** `service`, `build`, `repair`, `strip`, `reset`, `undo` and the instant `turn`, `torque`, `fit`, `remove`, `adjust`, `measure` as requests, with their buttons and agent tools.

**Cost.** One second of work takes about 20 ms of one core; a wheel with both pads, 622 s of work, about 13 s when nobody watches. A page gets up to 20 pictures a second of about 0.5 kB.

**Proof.** `test_mechanic.py`: the wrench in the hands leaves a screw as the law of the engine does; parts that nobody prepared come off by one procedure; no name of a part stands in the solver; the same steps take the same time and give the same car; no answer and no picture tells a torque that nobody read; over a whole wheel change the hands touch what they hold and the eyes see the work.

**The pull of a person.** A dragged handle is drawn by an arm like a spring: 15 cm ahead of it is all the strength of the hand, less is less, and it tires when nobody draws on. So a small screw is felt to sit before it breaks. `until: snug` is the same for an agent: a light hand (15 N) that stops where the screw sits.

**Hold.** Small heads lie between the pads of thumb and two fingers, broad sides under a flat hand, all else in the fist. Where the thumb finds no room beside the metal, the hand tries it from another side. `work_touches` measures the gap between palm, pads and thing, and how deep a bone is in it. A hold is good when the palm or two pads (thumb and a finger at a screw) lie within 4 mm and no bone is deeper than 6 mm.

**A wheel** is broad and thin, so it is carried upright with a hand on each side of the rim. When it turns, each hand slides along its outside to where it would hold the new pose. Head and chest keep off it.

**Delay.** The page draws the pictures 0.13 s late, so that movement is smooth, and 0.055 s late while a person draws. A drag is asked for at the next picture of the screen, and its answer has the movement in it. A step under way keeps to the clock down to one request in three seconds.

**Eyes.** Who works wants to see the place of the work and his own hand. `hidden` sends a ray from the place to the eye through all metal, what the hands hold and the arms. The stance is chosen with it, and with the wish to look at a screw from in front, but no view is worth an arm or a body in the metal; then the head leans up to 13 cm to the side, up or back, and an elbow that is before the work swings away. The pose carries the eye, what it looks at and how much of that is hidden (`dim`). `look_on` finds by the same rays where an onlooker stands: past car, wheel and mechanic, not behind his back, and with little of him in the picture. Where only the opening round the hands is free, the place is in there. The page uses that place for "Beside the hands", and goes there from "Own eyes" when the car hides more than half of the work for a second.

**Hearing.** `hearing.py` says what a driver hears of loose things: where, how loud, how often, and at which place of the track it began. No part is named, and none is known there. The engine gives the power, rate and place of the blows. `physics/hearing.hpp` turns them into sound: a ten-thousandth of the energy of a blow, summed over 50 ms, against tyres, wind and engine at that moment. What does not stand out of the noise is not told. A drive for an agent and the owner's own drive use the same text.

**Not there yet.** Coolant and brake fluid cannot be drained or filled by hand. A second pair of hands is missing for what is too long for one person, such as the rear clamshell or the flat floor; the oil filter is above that floor. A helper, jack, engine crane and stand in use, so heavy parts are refused. Cleaning. A hose cannot be bent aside: it has to come off at both ends. An adjuster is moved by hand without its tool. The wheel does not sag when the car is lifted. A part comes off in a straight line or round one corner. Falling parts do not hit each other: that belongs to the solver for loose parts.

### Building the engine

- Every engine part has `sub`, the stage of the work it belongs to, and `parts` is in a valid order of assembly. The page folds its lists by `sub` and shows what goes on next in that order, from `needs`. Without `sub` a group is a plain list. A part with `kit` in its state is off the car and still mounted on its `carrier`; the page draws it there.
- "What goes on next" puts loose screws first and then every part whose `needs` are fitted. Equal pieces, that is the same kind, stage and shape, are one entry. The entry warns when it closes up something that was not read or is out of range. One button may fit them all; it sends one `fit` for each piece.
- **Measuring.** `/parts` has `gauges`: `{id, name, part, tool, unit, low, high, step, on, off, change, gain, effect}`. `on` and `off` are the parts that must be fitted or removed first. `change` is the adjuster that moves the reading, or null when only a new part helps, and `gain` is the change of the reading per unit of it. `effect` says in one sentence what a wrong reading does. `{op:'measure', id}` changes nothing on the car. The answer has `measured`, a list of `{id, value, unit, low, high, ok}`; its `low` and `high` count, as they can depend on the version. The page keeps readings for the visit, marks them old when a part or setting they depend on changes, and works out what the sizes next to the best one would read.
- **Stand.** The stand is a view. The frame of the whole car moves and turns so that the engine is on the stand, and everything else is left out. Nothing changes in the assembly. Parts around the engine still hold it, and the page offers to take them off.
- **Hidden parts.** `UNDER` and `SHUT` in `race/garage.js` name the parts that are not drawn while the closed engine or the tail covers them and the eye is more than a metre away. The lists were measured by drawing each view with and without them, 520 × 340 pixels: at most 27 of 176,800 pixels differ. Cams, tappets, caps and head bolts are not in the lists because they show through gaps. Gaskets, plugs, seals, chain tensioner and the oil itself are not in them either: they can be seen from outside, so your own garage draws them. `INNER` in `race/look.js` holds them too, but only decides what a rival may know. Measure again when a shape of block, head or cover changes.

### Shell and paint

- `parts/shells.py` holds the sizes of the body panels and what they do to the air, each with its law or marked as an estimate. `tools/measure_shells.mjs` measures the areas on the drawn shapes; run it again when a shape in `race/shell.js` changes.
- `arch.fl` to `arch.rr` and `fin` are parts of their own on the clamshells, with their own screws. The other shells are versions of the clamshells, doors, roof, skirts, dive planes and mirrors.
- Rim version `broad` takes a tyre 5 cm wider, `Spec.size(c)`. The tyre is heavier in proportion and its grip follows the load sensitivity of the rubber. `inspect()` stops a car whose tyre stands outside its arch (`shells.LIMIT`), so broad rims or thick spacers need the wide arches. Spacers go to 40 mm.
- `{op:'paint', base, second, finish, pattern, number, name, rims, calipers}` changes the entries that are given; null goes back to the paint of delivery. `paint.py` checks every value and names what is allowed. It returns `changed.paint` with all eight keys. `state().paint`, saves and own builds hold it, a plan has `paint: [now, then]` when it differs, and `/parts` lists the choices as `paint`.
- Paint weighs what its films weigh, on the panels that are painted. It does nothing else.

### What a car looks like

`look.py` turns an assembly into a small dictionary, and `race/look.js` draws it, in the garage as well as on the track.

- A look is `{off, lost, variant, set, harm, paint}` with only what differs from the standard car. Its name is a hash of its content.
- Every car in a race state carries the name as `look`. `POST /arena` with `{op:'look', key, ids}` returns `{looks:{name: look}}`; a client asks once for each new name. `POST /garage` with `{owner, op:'look'}` returns `{name, look, stance}`; the menu uses `stance` (camber, toe, ride height).
- During a race the look comes from the assembly's own damage rules, tried on a copy, so the track and the garage lose the same parts.
- A row of `loose` has `joint`, and for bodywork `at`, the origin of the free body on the car. `/parts` has `joined`, the parts on each bodywork joint. The client cuts those parts out of the car and moves them with the body.
- A bodywork joint ignores parts that are not fitted: without the wing its posts stay on, and nothing is reported as lost.
- **Dents.** A row of `hits` also has `on` (the point on the car, chassis axes) and `way` (the direction the metal is pushed). `damage(report)` takes them as `dents` and keeps up to 40 as `[x, y, z, way x, y, z, depth m, scraping]`. The save and the snapshot hold `dents: {list, mended}`, and a look holds `dents` and `mended`. `mended[part]` is the number of dents that are older than the part, which it does not show. A new or repaired part, and a full service, set it.
- `press()` in `race/car.js` bends the shape for the track, the menu and the garage. `Damage.press` and `RaceCar.strike` use the same formula for the depth, so change both together.
- **Glass.** The windscreen and a glass roof are laminated: they stay clear and crack around the nearest dent. Other panes are tempered and vanish when broken. A glass roof has no lining.
- `mend()` in `race/car.js` corrects normals of the car model after loading. Without it the panel seams look dotted.
- **Shells.** `race/shell.js` fits arches, louvres, scoop, fin and camera pods to the surface of the car model, near and far, and stretches everything behind the rear wheels for the long tail. `Showroom.body` uses it for whole cars, and `panelOf` in `race/garage.js` for single parts.
- **Paint.** `Livery.coat(paint)` in `race/car.js` changes colours, finish, pattern and signs without a new shader. Pattern and signs are placed in metres on the undamaged car; the garage hands them over as attribute `spot`. Text is drawn on a canvas, never as HTML. The livery comes before scrapes and dirt in the shader, so both go through it.
- Glass fibre and aluminium panels look like carbon ones under paint, so the look leaves them out. Bare carbon is drawn on them too.
- A new version of a part that should look different needs a line in `version()` in `race/look.js`. `parts/solids.py` knows the standard shapes only.
Agents send op `garage` with `do:{...}` to `/arena` with their driver key while a shared room waits to start.

## Hosted room protocol

Each hosted room has one simulation thread and one native world. Shared races advance at 40 ticks/s while there are entrants. `Room.step(dt)` remains a synchronous call for tests and benchmarks. A race seed determines each driver's initial error and each rival's form. The host stamps accepted commands with its monotonic clock and advances to the last complete tick before applying them. An agent can attach an integer `seq` to each action, increasing within its session. Validation and the sequence check precede changes to driving controls.

- State and observation responses use the last published tick. The grid, personal telemetry and appearances come from that publication. Exact tread temperatures and the configured rev limiter belong to the team’s own car. The shared grid supplies wheel motion, contact loads and slip for trackside effects. A sliding car also publishes coarse tread-temperature bands for smoke and sound. Manager events are consumed once, and external agents can read their last 30 radio messages by sequence number.
- `clock` is simulated seconds. `lag` is seconds of racing wall time the simulation has fallen behind, including discarded debt. Catch-up is limited to four 25 ms ticks per wake. Paused and preparation time do not count. In a solo session the manager page must remain active within three seconds. Send `{op:"pause", key, paused:true}` or `paused:false` for an idempotent button.
- An authenticated team request renews its 60 s presence lease. An absent driver first eases off. On expiry the crew completes any job already in progress, the entrant retires, the garage is settled once, and both session keys expire. The last departure closes the room. Waiting and preparing sessions also expire. A shared race has no page pause.
- Grid slots compact before the start. A finisher's time is interpolated between stations on either side of the line within the final tick. A fuel or parts stop reconfigures the existing native car. Explicit tyre, disc and pad corner masks identify new material. The garage receives only wear accrued since the preceding settlement. A fitted tyre retains its circumferential flat spots across races. A replacement starts with its own tread profile. The garage’s configured starting fuel is retained between races.
- The owner's garage look describes the assembly. On-track looks report visible parts and damage, including exposed parts when a cover comes off. A change to an attached part becomes visible within half a simulated second.
- `RACE_DATA_HOME` selects host data storage for garages, history, learned trials, private model state and native build products. A writable checkout retains its existing defaults. On read-only installations the fallback is `$XDG_DATA_HOME/blue-racing` or `~/.local/share/blue-racing`. An existing garage is read from its old location until the first new save. Existing SQLite history is copied consistently on first use. The source saves stay in place. A cold native build needs a C++17 compiler. Hosting external agents needs Python and NumPy. The built-in model and chat load their additional dependencies on first use.
