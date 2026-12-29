# Car model

The C++17 implementation uses the functions in [the mechanics catalogue](../physics/LAWS.md) and [the matter catalogue](../physics/LAWS-matter.md). The C ABI is in engine.h. There are **no additions to spec.def or joints.def**.

## Coordinates and data

Dimensions are metres, mass kg, inertia kg m², torque N m, pressure Pa, power W, energy J. Python accepts a flat spec or a dictionary of the named groups. SPEC, STATE, MEASURE and JOINTS map group names to flat-array slices. Arrays within a group are corner-major in FL, FR, RL, RR order. Python car_joint accepts a flat index or a (group, index) tuple. car_joints returns one row per physical connection and clears its load and slip counters. C car_state returns the number of doubles written. The caller allocates output buffers using the .def files.

Car +X points left, +Y up and +Z forward. Steering and track-relative yaw are positive to the right. World position is the chassis design origin. Quaternions are scalar-first and rotate local vectors into the parent frame. Wheel positions and orientations are relative to the chassis, excluding spin. Spin is relative to the upright about its positive axle. Chassis velocity and inertial acceleration are at its current mass centre, expressed in body axes. Angular velocity is rad/s. Track distance is continuous across laps. Surface codes are 0 paved, 1 kerb, 2 grass. Surface temperatures exposed to applications are Celsius. The thermal laws operate in kelvin. Cold gauge pressure is in Pa, boost is gauge Pa, fuel is kg and fuel_burn is kg/s. Tyre wear and hull damage are fractions. Pad and disc wear are metres lost per rubbing face. The eight damage zones use bit 0 for right, bit 1 for rear and bit 2 for upper.

world_loose returns 12 doubles per separated body: car index, joint index, world position xyz, world quaternion wxyz, and world linear velocity xyz. It is a snapshot and can be read repeatedly. world_events consumes up to the requested number of seven-double rows. The 512-entry FIFO retains the newest contacts. Empty track data selects an infinite smooth laboratory plate without rails. Race stations are 4 m apart. Horizontally the centre line follows the chord-scaled cubic Hermite basis in track.js. Local elevation interpolates the supplied station heights. Patch samples distinguish the 6 m road edge from the 10 m rail.

The library is built atomically in engine/.cache/engine. Its key includes source and header bytes, schema files, compiler path, executable identity and version, flags and platform. The C++ standard library is the only native dependency. World copies share immutable track and specification data. Dynamic bodies, elastoplastic post displacements, temperatures, control state, clock remainder and event queues belong to each copy.

## Mechanics and calibration

- **Mass and motion.** The mass field includes fitted aero parts and the motor. Driver, fuel, links, uprights and complete rolling assemblies are additional. Each end of a link receives half its mass. The motor is subtracted from the rigid shell and supported on four elastomer mounts. Parallel-axis sums determine each mass centre and full inertia tensor. Tank mass properties are refreshed in 50 g increments. The world normally uses a 0.5 ms step and supports smaller requested steps. Impulses change linear and spatial angular momentum before pose integration. Axial rotor momentum is transported as its support rotates. See Goldstein, *Classical Mechanics*, rigid-body dynamics.
- **Geometry.** On assembly the five actual link lengths define five spheres around the inboard points. A damped Newton solve closes all five while fixing hub height. It tries neighbouring heights if the design-height slice is infeasible. C car_add returns −2 on incompatible lengths. The assembly then settles on a plate with lateral slip released, as on alignment turn plates. Respec fits and settles the replacement geometry before mapping it to the old chassis pose. The rack displaces the front tie-rod anchors by the signed rack_per_rad. Hub face alignment fields use radians. The reported camber and toe use degrees, positive outward top and inward leading edge, respectively.
- **Links and springs.** Each upright has six independent body coordinates. Link force is based on actual end-to-end extension outside the free-play gap. The two attachment states supply the limiting stiffness, slip and strength. The metal reference tube has an estimated 240 mm² effective section and 70 GPa modulus. Five coupled backward-Euler rows per corner use full translational and rotational point mobility. When consecutive linearizations differ little the solver reuses its tangent for up to eight steps, while recomputing exact endpoint residuals and moment arms. Clearance, slip, fracture and refitting invalidate the reduction. The coil pickup uses virtual work at the lower arm fraction. Spring free length plus seat position sets preload. Opposed strokes supply bar torque. Bump and rebound forces interpolate the supplied force/speed tables. See Milliken & Milliken, *Race Car Vehicle Dynamics*, suspension geometry and installation ratios.
- **Contact and rubber.** The lowest rim point is the projection of the ground normal onto the plane of the disc, scaled to its loaded radius. Four patch samples determine mean elevation and surface. The gas temperature and cold fill set gauge pressure; the carcass and pressure-supported membrane act in parallel. A convected shear state builds up with slip velocity and relaxes as material crosses the patch, including zero transport at rest. Directional compliance changes the elastic slope along the direction of slip. The force and aligning moment come from the isotropic brush_patch law. The breakaway and sliding coefficients sample the same temperature-, pressure- and speed-dependent adhesion and hysteresis curve. A tabulation interpolates that material law; the brush integral itself runs at each contact step. Signed interfacial work supplies heat and abrasion. During a locked slide wear concentrates at one spin phase. Carcass failure releases pressure. The carbon-black compound parameters and thermal capacities are engineering estimates. See the rubber equations and quadrature comparisons in LAWS-matter.md.
- **Propulsion.** The reference uses an estimated 4 L four-stroke engine with a 10.2:1 compression ratio. Two tables, without boost and with it, give the filling of the cylinders and the torque at 16 speeds (see "Engine, turbochargers and cooling"); the state of the plenum picks between them. Each cycle takes its air mass from intake density and filling, meters available fuel, allocates work, coolant and exhaust energy, and applies net crank torque. The crank applies an equal reaction to its housing. The turbochargers are turned by the exhaust and fill the pipes behind them. The clutch exchanges angular impulse through the requested gear ratio and limits it by normal capacity. A power loss cannot reverse a stopped shaft. The output drives the mean rear speed through torsional compliance; a limited-slip friction pair opposes the speed difference within preload and torque-dependent limits. The launch controller meters clutch capacity, and the sequential shift controller inhibits upshifts under high slip or traction cuts. See Heywood, *Internal Combustion Engine Fundamentals*, volumetric efficiency and indicated work, and Shigley, *Mechanical Engineering Design*, power transmission.
- **Brakes and thermal state.** Master force is pedal force × lever ratio × axle balance. Steady line pressure is force/master area; entrained gas increases displaced volume and take-up time. Each pad torque uses line pressure, single-side piston area, two working faces, effective radius and pad friction at disc temperature. An axial friction impulse acts on both rotor and support. Its heat equals impulse times average relative angular speed. A fully held rotor joins the support inertia for the link solve and separates again at the end of the step. Discs reject heat by convection and radiation. Tread, carcass and contained gas exchange heat. Cooling area is projected exchanger area with estimated effective conductance including fins. ABS and traction control sense wheel slip; stability control can add individual braking. See Limpert, *Brake Design and Safety*, and Incropera et al., *Fundamentals of Heat and Mass Transfer*.
- **Aero and impact.** Each fitted surface sees dynamic pressure and applies drag, side force and lift at its own hard point. In this spec positive aero_lift is downforce and aero coefficients include area in m². Each panel samples the same body velocity and angular velocity at the start of a step. Its hard point contributes to one resultant force and moment about the mass centre. A leader's own airspeed drives its wake deficit. A detached panel removes its force and mass from the shell. Body contact uses oriented boxes, point mobility and friction. Restitution follows from the unloading stiffness and permanent work. For vehicle-to-vehicle and guard-beam impulses the fast attached structural modes share a common velocity increment; their pre-impact relative velocities remain. Ground contacts act on the hull directly. The guard beam spans 4 m, bears between heights 0.32 and 0.81 m and has bending compliance plus a yielding post. Post set persists in each world. Plastic work drives localized crush. The force scale, hardening and crush strokes are estimates. The public energy channels report impact crush work by zone, dissipative contact, driveline and damper heat, and stored suspension/contact energy. rail_work_j integrates the normal rail impulse against mean point velocity, excluding the plastic work assigned to the shell. It includes recoverable beam work and external rail losses. See Stronge, *Impact Mechanics*, and Gere, *Mechanics of Materials*, beam compliance and hardening.
- **Garage.** car_measure runs the same fit and settle, measures hub reactions and floor heights at both axle planes, and solves the instantaneous linkage Jacobian. A unit hub heave gives coil motion ratio, wheel rate and a contact-point velocity for the front-view roll centre. A unit rack displacement at fixed height gives the steering screw axis, caster and its ground intersection for scrub. Roll stiffness adds the active paired bar and axle wheel rates acting through their actual levers. The reported rate is the local elastic rate reflected by the motion ratio. Python raises ValueError on unsupported or singular assemblies. The native thread adapter's eight parameters and units are in engine.h.

## Limits

Bolts within each group are condensed into a joint state. Individual screws, free link fragments, bearing internals and liquid slosh are outside the rigid-body inventory. The tight wheel bearing uses a rigid translational reduction with a separate spin DOF. A loose mounting activates a compliant bearing and a detached wheel moves as a free body. The shell has a fixed central inertia tensor between mass changes. Local crush changes its contact geometry; torsional chassis flex, tearing panels and detailed three-dimensional buckling need a structural mesh. The rail has one lateral plastic state per post. There is no elevation mesh beyond the supplied centre profile. Aerodynamic maps, compound properties, damper curves, cooling conductance and crash strengths require component measurements for vehicle-specific predictions. Thermal gas pressure and tread wear are lumped states. The power unit has a cycle-averaged intake and generic heat exchangers rather than individual cylinder events. Garage roll centres and rates are local linearizations. A matched instrumented vehicle/barrier pulse and residual-crush dataset is needed to validate crash severity quantitatively.

## Checks

Run `python3 loop_transformer/engine/check_engine.py` for the local parallel suite, or pass `--sanitize` for the ASan/UBSan mechanics, matter and native car checks. The independent acceptance suite is test_engine.py. No network data is required for the simulations. The optional instrumented comparison requires an independently supplied barrier profile. The 19 numeric review examples are exercised in check_native.cpp. All 19 describe real problems in the reviewed revision. The retained tree already redistributed the remaining mass on separation and updated tank mass; those cases have explicit regression coverage.

## Reference measurements

On the smooth plate the 1,540 kg reference reaches 100 and 200 km/h from rest in 3.93 and 10.85 s. Terminal speed is 320.79 km/h. A stop from 100 km/h takes 33.32 m. The constant-speed skid pad peaks at 1.09 g. Front and rear floor measurements are 108.77 and 108.56 mm against a 108 mm design. The two-mass vertical linearizations using the measured wheel rates give 2.48/2.45 Hz sprung and 12.43/13.88 Hz unsprung (front/rear). These are tangent modes at static load. They are separate from the nonlinear frequency response over kerbs.

At a tread temperature of 70 °C the reference compound's sliding coefficient drops from breakaway by 12% at 3 m/s, 19% at 10 m/s and 23% at 30 m/s. The independent driver sustained a six-second 32 m radius drift and recovered from a separate induced slide.

## Game integration and crash review

The game checks load the local engine with this checkout's actual parts, all 112 joint settings, the Hermite circuit and its driver. Set `BLUE_RACING_GAME` to a game checkout to reproduce on another machine. The independent acceptance and driving-feel checks were supplied in matter commit `4254f73`. Use `python3 loop_transformer/engine/test_feel.py --game /path/to/game/loop_transformer` for both garage builds and the reference. Run `python3 loop_transformer/engine/check_engine.py --game-budget` for a 60 s grid of three standard and three drift cars. The timer distinguishes native physics from the complete Python room. The ten rail comparisons require a matched vehicle and barrier profile. Published frontal-wall measurements constrain the frontal structure only.

**Oil.** On the standard assembly the old Push run reached 142.2 °C at 75 s and retired after 267 s. The sump received every watt of mechanical friction. It also lacked a heat path back to the block. The new balance deposits 44% of friction in bearing/oil flow, 50% in hot metal including rings and liners, and assigns 6% to accessory losses outside the oil and jacket. These are estimated component shares. The direct combustion-to-jacket term counts indicated-cycle heat once. The block receives the liner share, exchanges heat bidirectionally with the oil and rejects heat into the water jacket. Gallery conductance is 0.55 ṁ cₚ for an estimated 8 cm³/rev pump at 80% delivery, limited to 40 L/min. Jacket conductance is 1.4 kW/K. Effective metal heat capacity is 750 J/(kg K) times 46% of unit mass, with a 25 kg minimum. See Heywood, *Internal Combustion Engine Fundamentals*, friction and heat transfer.

At 2 bar FMEP, 3.8 L and 7,000 rpm, friction is 44.3 kW and the oil share is 19.5 kW. The game's actual polynomial at that speed gives 40.15 N m, 29.4 kW total and 12.95 kW to oil. **oil_area is frontal core area in m²**, 0.23 for the standard build. Air-side conductance is (Nu k/L) × frontal area × 8 × 0.75. The factors represent wetted-area ratio and fin efficiency. The plate correlation uses L = 60 mm, through-core airspeed 0.24 of road speed and a natural-convection floor of 5 W/(m² K). A thermostat progressively opens near 99–119 °C. Conductance is refreshed every 16 ms at the default step, and heat is integrated each tick. Component data would improve these estimates. See Incropera et al., *Fundamentals of Heat and Mass Transfer*, external flow over a flat plate and extended surfaces.

**Crush and mount loads.** The previous 280 mm limit ended structural travel prematurely. Each face now has a foam or skin stage, progressive folding, cabin backing and elastic recovery. Axial force and deformation energy use the same envelope. In the front, folding starts after 80 mm with 208 kN force and 1.17 MN/m tangent. The stiff cabin begins at 80% of front overhang. At the rear, folding starts at 70 mm and the backing starts at 68% of rear overhang. Side clearance uses half-width less occupant space and roof clearance uses 24% of hull height. Backing slopes are 10, 12, 14 and 9 MN/m respectively. These are condensed structural estimates. A rail and its facing panel yield in series. A vehicle pair keeps its initial contact normal in body coordinates and integrates relative material-point velocity through unloading. Re-selecting the shallowest bounding-box axis during deep crush previously charged accumulated stroke to a fresh panel. The intersected frontal width partitions compressive work between left and right. The model still condenses the load to one resultant per pair.

The comparison fixtures are NHTSA NCAP-KAR-25-004 and NCAP-TRC-25-002, data sheets 12–13. The published maximum permanent strokes were 473 and 447 mm at 56.34 and 56.66 km/h. For two identical cars approaching at 56 km/h each the energy budget is 121 J/kg per car. Dynamic stopping travel, permanent set, distance-mean deceleration and pulse time-mean deceleration are measured separately. See [Outlander report](https://nrd-static.nhtsa.dot.gov/reports/vehdb/v10000/v15400/v15456R001.pdf) and [Murano report](https://nrd-static.nhtsa.dot.gov/reports/vehdb/v10000/v15400/v15406R001.pdf).

The assembly's supported powertrain is 311 kg. Each standard mount has 6 MN/m stiffness, 47.5 kN slip limit and 52.6 kN fracture load. On the earlier replay the shell scuffed the floor near s = 1002 m in fifth with four loaded tyres and no shift. A chassis-only position correction pulled it away from the motor and links without doing the matching impulse work. The mount load reached 43.7 kN during the scuff. The report of four fractures did not repeat on that replay. Ground contact now uses the deformed corner, its local normal and an implicit unilateral spring/damper impulse. The power unit receives collision loads through its mounts. The measured mount strengths need no increase. The rail cases and full Hatzenbach laps are in `test_game_rail` and `test_game_push`.

**Roof and finite state.** A nearest-world-height query can select the other lane at the trip fixture's crossing. The independent reconstruction of the earlier 24 m/s case found 26.3 mm of nominal clearance above the target lane and at least 7.7 mm after accounting for deformation and terrain. Floor events now include the first positive impulse even for slow contact. The native inverted-drop check locates that impulse at a deformed roof corner. The rail regression starts the standard assembly at s = 9000 m and 66 m/s and checks packed state and detached-body poses for seven seconds with opposite steering inputs. The historical 2.55 s NaN has not recurred. A stale rotor-lock flag on the early joint-failure path was also removed.

**Brake wear and pit work.** The old engine exposed temperature but no pad or disc recession. `pad_wear[4]` and `disc_wear[4]` now give cumulative depth lost in metres on each rubbing face. Archard wear uses the actual axial friction work, two faces, current friction coefficient, nominal hardness (300 MPa pad, 2 GPa iron) and temperature-dependent wear coefficients. Cold coefficients are 3×10⁻⁵ and 8×10⁻⁵. The temperature multiplier rises quadratically above 350/500 °C, over 180/200 K respectively. The pad area estimate is 1.4 times the single-side piston area. The disc swept area per face uses a 52 mm track. Exhausted pads lose torque capacity. Lost iron reduces thermal mass. These coefficients approximate an organic pad on an iron rotor. The native check compares cold and hot recession against independently measured rotor/support energy loss.

`world.car_respec(i, spec, tyres=[...], discs=[...], pads=[...])` accepts replacement corner indices (FL=0, FR=1, RL=2, RR=3). Changed tyre_tread, tyre_temp or tyre_radius implies a new tyre, changed disc_mass a new disc, and changed pad_depth new pads. Use the explicit bits for identical replacements. The C call and error codes are in engine.h. Fresh tyre rubber, carcass and gas use tyre_temp, wear starts at zero, and tread_depth reports fitted depth. A fresh disc starts at 20 °C. Retained corners keep their wear, flat spots and temperatures. Oil, block and coolant retain their temperature across the refit. Mixed replacements on the assembled drift car are checked in `test_game_pit`.

The race room passes the pad and disc wear channels to assembly damage at the end of a stint. The merged assembly supplies piston area for one bank and uses the same two-face torque convention as the engine.

**Driver feedback.** rack_force is the signed leftward load (N) from the front tie rods at their actual angles, including pneumatic trail, mechanical trail and impacts. steering_torque (N m) is its virtual-work equivalent at the road-wheel steering coordinate, positive for right steer. A physical handwheel needs its steering ratio and assistance map. The throttle now adds the negative intake/exhaust pressure loop on overrun, using a motored pressure floor of 25 kPa absolute. A closed 4 L four-stroke consumes 305 J of additional pumping work per cycle, corresponding to 24.3 N m at the crank before driveline losses. The existing full-load map defines the open-throttle operating point. block_temp and gas_temp are °C, oil_friction_w is W, tread_depth is m. All additions are appended state outputs. The spec and joint array sizes are unchanged.

### Measurements at the previous game integration

| Replay or fixture | Result |
|---|---|
| Standard Push, 20.832 km | 476.50 s. After 200 s the oil stayed at 114.2–118.9 °C and engine health finished at 1.00. Peak Hatzenbach mount load was 5.89 kN. |
| Standard Save fuel, same lap | 522.17 s. Oil stayed at 115.1–120.3 °C after 200 s, health finished at 1.00 and Hatzenbach mount load peaked at 5.78 kN. |
| Standard rail strike, 108 km/h at 25° | In the first 6 ms the largest single-step speed change was 0.074 m/s, suspension link peak 3.50 kN, mount peak 14.12 kN and zero joints separated. |
| Standard flat-plate stop from 100 km/h | 34.22 m to 0.1 m/s. Pad depth lost per face was 2.51–3.22 µm, disc depth lost per face 0.102–0.147 µm. |
| Standard glance, 54 km/h at 15° | In the first 6 ms the largest step was 0.012 m/s, link peak 2.13 kN and mount peak 2.77 kN. All joints survived the 250 ms observation. |
| Standard symmetric 56 km/h front ends | Per car, 460 mm permanent crush, 519 mm chassis stopping distance and 23.4 g distance-mean deceleration. Time to first zero longitudinal velocity was 52.5 ms. |
| Independent 1,540 kg frontal fixture | 467.5 mm residual crush, 88.4 kJ per front side, 24.76 g distance mean, 28.42 g rear-sensor time mean over 63.5 ms, restitution 0.139. The six unequal-mass loss ledgers closed within 1% of mechanical loss. |
| Real circuit, s = 9000 m, 66 m/s | Steering +0.28 / −0.30 rad gave first rail contact at 0.68 / 0.55 s. All reported states and separated-body poses stayed finite through 7 s. |
| Lateral trip and inverted drop | The 24 m/s target overturned and registered a roof-ground impulse within 1 mm of a nominal roof corner. The 18 m/s trip rotated about 94° in this revision. The separate inverted drop settled on the roof. |

On this host, six real cars (three of each build) advanced at least 2,135 m in 60 simulated seconds. Physics took 3.21 CPU s and the complete race room took 8.11 CPU s. The local reference circuit took 2.69 CPU s for six cars, with 6.91 µs for a world copy plus destruction. The independent reference workload took 3.27 CPU s and measured 6.69 µs median copy latency. The acceptance suite passed all 204 scored checks, and the driving-feel suite passed all 19. Twelve acceptance observations and 60 feel observations have no matched quantitative comparison. The local native checks also exercise the simultaneous aerodynamic wrench, hot and cold wear, overrun and roof support. Measured times depend on host load and CPU features.

Exact lap times can move with compiler floating-point evaluation and driver decisions. The performance check advances all six active cars at the 0.5 ms step. Shared setups reuse immutable material tables, and the preceding track projection seeds the next tick. The four-point paved-height sum uses the trigonometric addition identity in a uniform region. Native checks compare it with four direct samples over pavement, centre and verge. The build uses a separate AVX2 cache entry on Linux x86-64 when the kernel advertises support on every processor. Fused multiply-add is enabled when every reported processor supports it. Other targets use the baseline ISA. The generated build unit lets the compiler inline the matter laws directly. Finite-value checks remain enabled.

## Review disposition

| Review items | Corrected behavior and independent numeric check in check_native.cpp |
|---|---|
| 1–4 | Sliding at 1,000 N reaches 1,000 N in the slip direction, with 45° for equal components. The tilted 0.30 m radius transmits the 150 N m roll moment. A locked contact reads −1 in either direction. |
| 5–7 | Coupled point impulses enforce zero final normal velocity in the offset sticking collision. A 100 N s inclined impulse has −50 N s along Z. Separating the offset 20 kg mass leaves equal and opposite linear momenta. |
| 8–10 | The airborne rotor lock deposits 25 J and leaves 25 J in rotation. Opposing Cartesian contact-work terms sum to zero. The free motor housing takes −0.05 N m s from the crank impulse. |
| 11–15 | A stalled shaft stays at zero after efficiency loss, the missing differential transmits zero torque, and the last milligram of fuel supplies at most 44 J. Consuming 10 kg removes 98.1 N of weight. A common thread contact point preserves angular momentum. |
| 16–19 | Reversed helium flow is −0.018393 kg/s, the hydraulic force balance gives 5 MPa, and the stationary leader leaves the follower's 240 Pa dynamic pressure unchanged. A half-stiff spring connection transmits 50 N per mm in the unit-ratio example. |

### Direction selection and engine brackets

The gearbox previously had forward pairs only. Hold gear request `car_input[3] = -1` for reverse. Zero requests automatic forward drive and 1–7 request a forward gear. A direction change waits until longitudinal speed is below 0.75 m/s and opens the clutch for the normal shift interval. Both pedals keep their functions. State gear is −1 in reverse. The existing spec's `ratio[0] = 0` selects a −3.20 reverse pair. A negative `ratio[0]` gives the signed tooth-count ratio before the final drive. Reverse transmits crank work through the same clutch, compliant shafts and differential as the forward pairs. In the native standard-build rail fixture, 45% pedal gave 2.93 m of clearance and −5.29 m/s after 1.5 s, with zero separations.

The assembly now supplies `mount_rate[4]` in N/m and `mount_pos[12]` in metres, xyz in car coordinates. Both use front left, front right, rear left, rear right order. A zero rate removes that support. The reference has four 1.5 MN/m mounts. The standard build has four 6 MN/m mounts, and a solid replacement in the front right changes only its rate to 40 MN/m. At spawn and respec the solver subtracts the actual engine CG from each bracket centre to obtain the lever arm. The previous engine centred the four mounts on the power unit. On the standard car its CG is at z = −1.019 m while the mount pattern is centred at −0.930 m. Centring the brackets on the mass understated the rear mount loads.

Python accepts a scalar `mount_rate` as four equal rates, and accepts the earlier packed spec with that scalar. Missing or all-zero `mount_pos` uses the previous symmetric pattern relative to the engine CG (half-width 0.30/0.28 m front/rear, half-length 0.31 m, height −0.02 m). C callers build their array using the current spec.def. Existing `car_mount_rates` calls still override the installed rates until a change to the rate vector in a replacement spec. The assembly sends the fitted components at placement and in the pits.

In the 25° rail fixture the old contact gave 36/71 mm maximum crush at 100/180 km/h. At 180 km/h the rear mounts broke 81.5 ms after first contact and the front pair broke 1 ms later. The reported joint demands were 52.8–55.5 kN against 52.58 kN ultimate. None of the suspension bump stops had engaged. The standard 311 kg power unit is a separate inertial body. During an impact the yaw acceleration at the rear of the chassis can exceed the acceleration at its mass centre.

| Standard build, 25° rail at 0.5 ms with metal contact refined to 0.125 ms | 100 km/h | 180 km/h |
|---|---:|---:|
| Peak chassis acceleration at engine CG | 16.9 g | 36.8 g |
| Peak engine specific acceleration | 14.4 g | 37.1 g |
| Resultant transmitted force, engine mass × specific acceleration | 43.9 kN | 113.1 kN |
| Highest individual mount demand | 14.8 kN | 35.7 kN |
| Engine mount separations | 0 | 0 |
| Maximum front-left suspension bump-stop compression | 0.0 mm | 0.0 mm |
| Maximum additional front-left stop force | 0.0 kN | 0.0 kN |

The standard coil has a 30 mm gap from its design length to stop engagement. The stop then adds 180 kN/m, changing the front coil rate from 147 to 327 kN/m and the rear from 220 to 400 kN/m. The attached suspension never closed this gap in these strikes. Peak engine forces occurred 236.5/166.5 ms after first contact. The largest mount deflections were 2.4 and 5.8 mm. Both fixture demands stayed below the 47.53 kN bending limit. The engine mount catalogue has no measured internal snubber gap or post-bottoming curve. The simulation uses its supplied elastomer rates. The per-tick vector sum of the applied bracket forces matched the motor's mass times its change of velocity per second, after subtracting gravity, within 0.000001 N. Four 6 MN/m mounts and a 311 kg motor give a 44.2 Hz rigid translation mode. In the prescribed-base acceleration bench the exact damped step gives a 1.780× overshoot. At 0.5 ms backward Euler gives 1.646× and the solution approaches the exact curve at first order under step refinement. At 0.25 and 0.125 ms the 180 km/h motor peaks were 37.6 and 37.8 g. No mount fractured at either step size.

The assembly's 52.58 kN rupture value is 0.6 times the 87.64 kN tensile ultimate of the single M12 grade 10.9 case bolt. It is a conservative common threshold across directions. Lateral load acts along that bolt and across the two vertical M10 grade 10.9 base bolts. Their combined catalogue shear ultimate is 72.37 kN. Joint loads report axial force along the body-side bolts and transverse force across their seats. Direction-dependent rupture for the two separate interfaces would require their respective strengths and bolt axes in the assembly handover.

### Exposed wheels and sliding bodywork

Previously the beam applied a tyre strike directly to the chassis assembly. Opposing wheels could pass through each other. The wheel supports now receive the impulses at the common world contact point. Spin takes the moment around its axle and the upright takes the remaining moment. A flexing or separated bearing uses its own body. A separated wheel follows its own rail station even after its parent leaves.

Two rounded cylindrical shoulders share their radial compliance in series. A wheel beside the beam uses the steel band from 0.32 to 0.81 m above the ground. Previously bent posts retain their set. The beam deflects locally under the loaded shell and wheel. The lateral and vertical tyre rates share the spec's pressure-dependent carcass stiffness. The dry sliding coefficients of 0.70 between exposed tyres and 0.52 against painted steel are engineering estimates.

Two standard assemblies at 20 and 8 m/s first touched wheels with 19.8 mm between their hulls. A standard assembly at 30 m/s glancing along the beam at 0.6° registered its first impulse 7.9 mm outside the side panel, with zero shell crush. A spinning interlock in the native fixture transferred 0.182 N s normal and 0.127 N s upward while conserving rotor-inclusive angular momentum.

C and Python expose `world_scrapes`. Each row contains car ID, hull corner, world xyz in metres, slip speed in m/s and normal force in N. Each corner reports the sample with the largest normal force times slip speed in the latest public step. Repeated reads give the same samples. A scrape at rest can report normal force with zero slip. Dry bodywork retains Coulomb friction 0.57. With aero disabled at 12 m/s, the standard body stopped in 12.88 m on both its roof and its side, against 12.88 m from energy balance. These are dry-surface estimates.

## Operating loads at fasteners

The rack and front/rear subframes previously carried no reported force. Each solved link now contributes its equal and opposite reaction at the chassis pickup. The two front tie rods also load the rack. The subframe bolts point fore/aft, +Z on the front and −Z on the rear. The rack clamps face −Z. A loose housing can translate in the plane of its bolt holes. Its displaced position moves all the pickups on that housing together. The seat integrates sliding inertia, clamp friction, connected link stiffness and a stop at the hole radius. Housing rotation and individual bolt force couples within a bracket remain unresolved.

A caliper bracket sees the delivered pad torque divided by its working radius. At lock the relative angular impulse determines the force. A loose bracket follows the disc until its clearance is taken up, including reversals. Brake pressure alone previously enabled braking without transmitting any load to the caliper joint. A panel now loads its mounting in its catalogue bolt direction. The wing posts have lateral through-bolts, so wing downforce acts in shear. A loose panel can move in its mounting plane, and transmits its stopping impulse when it seats.

The head previously had only an attached/detached flag. Each bank now sees the peak firing-force envelope for one 86 mm bore. Peak absolute pressure combines polytropic compression of the inlet charge with early heat release in the clearance volume. Atmospheric pressure is subtracted for the separating force. The gas orifice uses absolute pressure. One fourth of the bank clamp seals the active chamber. Compliance above that clamp opens the fire ring. Gas discharges through a quarter of the circumference for a 60° crank interval using the compressible orifice law; a communicating coolant passage uses 3% of that area and a 100 kPa differential. Lift beyond 0.25 mm leaves a permanent leak, capped at a 0.5 mm residual gap. These are gasket geometry and stiffness estimates. The pressure envelope does not resolve individual fastener stresses or count firing cycles for fatigue. Gas loss reduces the useful cycle work and coolant loss reduces the heat capacity of the jacket. State exposes `coolant_remaining` (kg, initially the spec fill) and `gasket_gap[2]` (m, initially zero).

`car_joint_loads` and the Python method of the same name read and clear an independent envelope, one triple per joint in `joints.def` order. Values are minimum axial force, maximum axial force (tension positive), and peak transverse magnitude, all in N. Unloaded intervals return zeros. `car_measure` returns the same components at the end of its flat-plate settle as `joint_axial_min`, `joint_axial_max` and `joint_shear_max`. The existing `car_joints` readout retains resultant peak, transverse travel and separation. Exact total group clamp and breakaway force in N can be supplied by `car_joint_clamp(car,joint,preload,transverse)` after each `car_joint`. The four-value joint input contains bending and fracture limits but does not encode the actual clamp. Its fallback estimates clamp as 0.80 × rupture load × min(1, stiffness factor²), with breakaway 0.16 × clamp. Grouped joints with multiple fastener orientations report the representative load path.

On the standard 38 m/s flat-road pull/steer/brake check, nominal peak transverse forces were 11.32 kN at the left front caliper, 7.14 kN at the rack, 5.59 kN at the front subframe and 0.370 kN at the rear wing. The front subframe ranged from −9.61 to +0.050 kN axial. Head force reached 45.77 kN axial with zero shear and zero transverse travel. A 1 N·m left head assembly loses coolant, breaches the left seal and reduces acceleration in `test_assembly_reactions`. `mounting_reactions` checks force projections, pad torque divided by radius, the portion of a brake impulse lost while taking up 0.34 mm, and pressure times bore area.

The merged game's `Assembly.wear` accepts six columns. `car_joint_feedback(world, car, out)` and `world.car_joint_feedback(car)` read and clear both envelopes together, with one row per joint in `joints.def` order. The six columns are resultant peak (N), summed transverse travel (m), separated (0/1), axial minimum (N), axial maximum (N), and shear maximum (N). Separation persists until repair. Both existing three-column calls retain independent counters. The existing single-threaded arena reads them consecutively and sends their horizontal concatenation to `Assembly.wear`. `test_wear_feedback` verifies that this equals a combined read from an identical world and that a subsequent read clears the interval while preserving separation. Synchronize concurrent access to a world in the caller.

## Bumper and structural contact review

The starting revision already kept the same material points through a collision. Its six unequal-mass ledgers closed within 1%, and the symmetric 56 km/h test gave 28.42 g time mean, restitution 0.139 and 88.4 kJ on each front side. A separate defect survived in the assembled cars. At 10 m/s closing speed the leading contact on the tall rectangular face was 0.72 m above the road. Four hundredths of a second later the struck car hit the ground at 3.6 m/s.

The front and rear crash housings in `parts/chassis.py` are centred at 0.32 m in car space and 0.14 m tall. Their mounting screws lie between 0.23 and 0.41 m. The engine uses this installation height for the effective load band across the fascia. The overlapping band sets the pressure centroid in both body frames. If one beam passes above the other, the surrounding hard face is recessed by an estimated 30 mm. End-on loading and unloading stiffness scale with the projected area engaged. The solver clips the opposing face into structural quadrants and allocates each increment of plastic work once. As the 0.20 m front or 0.30 m rear housing folds, the backing structure progressively shares work over the face. A newly reached zone accumulates deformation from that point onward. The transverse fascia and the backing transition are lumped estimates. The eight damage zones cannot resolve an individual rail folding or a skin tearing around it.

Decorative parts receive their own aerodynamic, weight and inertial loads. For a panel with mass m and offset r, the support force is m(a + α × r + ω × (ω × r) − g) − Fₐ. The opposite force loads the panel bolts. Both loading and unloading enter this check. At separation the solver returns the unsupported impulse to the free part and the opposite impulse to the shell. `panel_inertia` gives 1 and 2 kN for supported 10 and 20 kg panels at 100 m/s². `test_game_bump` additionally checks both complete standard assemblies, including the actual strengths of the wing, two clams and doors.

In `loop_benchmark/bump.py`, contact moved to 0.32 m at 10 m/s closing speed. The 30 ms pitch peaks fell to about 0.1 rad/s on each car. Neither car touched the ground in the next 300 ms. The 27 km/h fixture also kept both cars' panels. In the reference full-width 56 km/h comparison, permanent crush was 469 mm. For the six unequal-mass impacts the restitution range was 0.17–0.23. See `ncap`, `crash`, `damage_location` and `crash_attachments` in the independent suite.


The physics step remains 0.5 ms. The single radial row at each engine bracket uses algebraic elimination of the same implicit spring and damper as the block solver. One combined point impulse applies the radial force and transverse damping. The five-link solve returns its net impulse to the subframe. Signed extrema use squared shear magnitudes until readout. On rigidly mounted panels the aerodynamic force and moment can be held in body coordinates for up to 2 ms. A 0.1 m/s change in local speed, 0.01 rad/s change in angular velocity, 1 mm of ride change or 0.05 m/s wake change triggers a fresh sample. Loose mounts and rotations above 1 rad/s are sampled each tick. The prescribed-flow comparison checks force and moment within 0.6% of evaluating every tick and checks immediate response to a 25 m/s wind step. Ground rejection uses an upper bound on the track profile and surface relief. Deformed bodies still receive per-corner tests.

### Merged-game verification

| Fixture | Measurement |
|---|---|
| Two standard cars, 7.5 m/s rear-end bump | 0.317 m contact height, 39 ms of compression, 221 kN peak. Wing 1.46 kN, front/rear clams 2.48/2.90 kN, left door 2.67 kN. All stayed attached. |
| Two standard cars, 10 m/s rear-end bump | 0.321 m contact height, 41 ms of compression, 266 kN peak. No hull-ground impulse in the next 300 ms. |
| Standard cars, 56 km/h per car head-on | 470 mm greatest residual deformation, 496 mm chassis stopping travel and 24.5 g distance mean. Lower and upper front zones absorbed about 137 and 42 kJ per car. |
| Six unequal-mass strikes | Absolute energy residuals 0.07–4.55 kJ, all below 0.6% of mechanical loss. The whole-episode momentum check runs in every case. Three cases now stay clear of the floor, so the independent suite omits their conditional pre-floor checks. |
| Reference, straight and circle | 0–100 km/h in 3.93 s, 0–200 in 10.85 s, 320.8 km/h terminal speed, 33.32 m from 100 km/h to rest, 1.09 g on the 100 km/h circle. |
| Three standard and three drift assemblies for 60 s | 3.77 CPU s on one AMD EPYC 7702P core, shortest run 2,136 m. The entire Python race room took 10.36 CPU s. Scheduling and simultaneous work on the sibling hardware thread affect these times. |

The compiled library snapshots its sources and schemas together on a cache miss. The one-core timers bind only their own process to an available core on Linux and restore its affinity afterward.

The final run passed 201 independent acceptance checks, 19 driving-feel checks and 20 local test groups. The mechanics, matter and native fixtures passed with AddressSanitizer and UndefinedBehaviorSanitizer and warnings treated as errors. The independent six-car benchmark took 3.79 CPU s on one selected core, with 8.21 µs median world-copy latency. An unpinned run during a concurrent sanitizer build took 4.40 CPU s. The 4 s timing target applies to the one-core physics workload.


## Damage felt at a corner

The reduced lower arms carry the spring and damper through the lower-front link and the anti-roll drop link through the lower-rear one. Losing either end of the spring link previously left that end of the spring pushing an upright to which it was no longer attached. The force and its reported elastic store now go away with that attachment. Losing the drop link's supporting lower arm at either side also opens the anti-roll force path. Unloaded, collapsed tyres store no fictitious compression energy from the loss of inflation radius. The separated arm itself still has no independent swinging body.

On a standard assembly coasting straight from 28 m/s, a left-front blowout produced 0 Pa gauge pressure, a −6.6° heading change in two seconds and a floor scrape with peak normal force of 18.1 kN. Removing the wheel produced −6.5° and 18.0 kN. Their speeds at two seconds were 25.11 and 25.21 m/s versus 26.04 m/s intact. Floor sparks can use the measured slip speed and normal force from `world_scrapes`. Breaking the lower-front link shifted toe by 1.24° and reduced speed by 0.40 m/s at 1.2 s, with floor contact during 108 of 120 sampled intervals. A 0.7-severity bent rim in the assembly gave a 13.13 Hz vertical vibration peak at a measured 13.27 rev/s. These checks use the ordinary driver controls and assembly in `test_damaged_corner`.

The native fields `wheel_camber` and `wheel_toe` take radians. In this checkout, `damage.py` stores upright damage in degrees, `assembly.py` exports those degree values directly, and only the independent `statics.py` consumer converts them to radians. A 60% front impact on the left upright supplies −1.5 and −1.8. Treated as radians those give about −85.4° camber and −123.1° toe during the coast. The assembly needs to export `math.radians(bend.get('camber',0.))` and the equivalent for toe. The statics consumer must use those radian fields directly afterward. With matching SI units that case gave −3.63° camber, −1.79° toe and a −5.4° heading change at 1.2 s.

A rim dent keeps its depth and circumferential position across ordinary pit work. An explicit `car_respec(..., rims=[corner])` replaces the rim and clears the damage. C replacement bits 12–15 select FL, FR, RL and RR respectively. Tyre replacement alone preserves metal damage. For a locally flattened flange, `Corner::rim_runout(radius)` returns the lost radial support when that sector passes beneath the hub. The merged tyre solver subtracts this phased deficit from the uncompressed radius before applying the tread flat spot. Rotating imbalance remains a separate mass force. The native test compares actual road compression at the dent against an otherwise identical round rim.

## Pre-merge thermal investigation

For the long-run check, spawn one standard assembly on the flat plate at 38 m/s, apply controls `[0,.35,0]` in automatic and sample every five simulated seconds. The pre-merge checkout reached 57.6 m/s. At 1,200 s the FL/FR/RL/RR carcass temperatures were 140.3/141.3/205.9/206.7 °C, compared with surface temperatures of 62.6/63.0/88.8/89.0 °C. The first right rear and then the left rear burst by 1,335 and 1,345 s. Both front tyres remained intact at 1,500 s. Rear tread wear was about 0.25% before the failures and the tank still held 14 kg.

At 5,280 N per rear contact the present rolling loss deposits 0.68 × 5,280 × 0.0038 / 0.357 × 57.6 = 2.20 kW in each carcass. Its indirect route to ambient passes first through the 16 W/K carcass-to-tread conductance and then the 28.7 W/K surface-to-air conductance. Even without any slip heat, equilibrium is 20 + 2,201/16 + 2,201/28.7 = 234 °C, above the 485 K casing failure threshold. At 3,350 N the same calculation gives about 156 °C for a front tyre. Increasing the failure threshold would hide a heat-flow fault.

A separate fixed-load thermal replay started all nodes at 80 °C, used 57.6 m/s, 5,280 N, 0.6% longitudinal slip, 259 W tangential dissipation and 20 °C ambient. The present coefficients gave 210.5 °C rear carcass at 1,320 s. The tyre owner's pending band model uses 0.684 m² total belt area, about 41 W/K belt-to-core and 328 W/K skin-to-belt, and a flex arm depending on measured deflection. With those coefficients the replay gave a 69.7 °C surface, 76.1 °C belt and 127.2 °C carcass at 1,800 s. These are isolated heat-balance predictions. I also ran a read-only snapshot of the pending tyre and power implementation with the standard assembly and the same 35% automatic run. It completed 1,800 s at 57.59 m/s, with four intact tyres, rear carcasses at 126.6/127.3 °C, oil at 126.0 °C and health 1.00. This is a separate branch check. The three-band implementation is now merged. The Balanced endurance run below exercises it with the production driver.

In the failing run the vehicle spun after the first blowout. At 1,340 s it travelled backwards at 12.3 m/s in fourth with right-rear slip −6.72. The old automatic upshift gate tested signed slip below +0.23 and absolute chassis speed, so it permitted a shift while that powered contact was sliding violently in the wrong direction. At 1,345 s the car was stationary in seventh with rear slip above +63 and 8,998 rpm. The forward selector now holds an otherwise requested automatic upshift during backwards travel or excessive negative driven slip. The independent wheel-temperature fault is described above.

The detached branch in `tyre.cpp` also returns before advancing the disc or gas/tread heat nodes. After a three-second stop from 55 m/s the left-front disc was 168.154 °C. Thirty seconds after wheel separation it still read exactly 168.154 °C, whereas its intact twin read 158.587 °C. Continue evolving temperatures on the component that retained each thermal mass, even after losing road support. The driveline likewise still samples the spin of a detached rear body even though that path no longer receives drive torque. For a separated branch at 60 rad/s and an assigned 250 N m, the omitted rotor work would be 15 kW. The differential should sample a retained hub/shaft rotor or an explicitly disconnected output.

Ground-effect aero also needed clearance sampled beneath each panel (done since, see Wind tunnel). Both snapshots subtracted ground elevation at the chassis station from panel world height. On an 8° uphill grade, a splitter 2.27 m ahead with an actual 75 mm clearance instead measures 391 mm. Its ground multiplier then fell from 1.610 to 1.054. On the corresponding descent the 15 mm floor clamp produced 1.975.

### Exact-angle guardrail strikes

The former side structure extended at full width to the nose. Its undeformed overlap hid the wheel even after the corner had folded. The nominal 100 and 180 km/h, 25° runs produced 36 and 71 mm of shell crush, respectively. The higher-speed run separated all four engine mounts while the struck-side wheels and links survived.

At rail height, horizontal support points sampled from `race/assets/car.glb` place the front cheek at approximately (1.08, 1.83) m in lateral and forward coordinates. The old box corner was at (1.10, 2.33) m. The engine now scales the sampled plan contour to the spec hull. The local clamshell folds before the load reaches the 1.50 m wide tub or forward crash housing. The shell and rubber shoulder can bear simultaneously, and steel beam bending at the wheel station depends on distance along the span from the loaded corner. The strain of newly reached material starts with its approach motion. The flange has its own contact normal at either edge of the band, its own folding law and a retained dent that rotates with the rim. The metal diameter of 0.508 m and widths come from the installed wheel catalogue. The local laminate and spoke load curves and the 60 kg effective beam/post mass are estimates.

The normal step remains 0.5 ms or the smaller requested value. During metal contact and its first 20 ms of decay, internal steps of at most 0.125 ms resolve the link motion. At 120 km/h and 15° the unrefined link solve had an energy residual of about 14 kJ. Refinement reduced the whole-episode residual to 4.1 kJ against an 8.1 kJ external-work allowance. Physical rod damping, sliding and fracture enter the loss ledger. Releasing spring energy and numerical integration loss are distinct in the mechanics ledger.

| Standard assembly at 25° | 100 km/h launch | 180 km/h launch |
|---|---:|---:|
| Actual speed immediately before contact | 84.4 km/h | 170.5 km/h |
| Speed 0.3 s after contact | 67.4 km/h | 136.1 km/h |
| First wheel contact relative to car origin, x / y / z | 1.107 / 0.330 / 1.754 m | 1.107 / 0.333 / 1.755 m |
| First measurable shell crush / first 0.1 mm rim set / front hub separation | 1.5 / 19.0 / 42.5 ms | 1.0 / 12.5 / 22.5 ms |
| Largest permanent shell crush | 278 mm | 361 mm |
| Left front / rear rim indentation | 41 / 35 mm | 62 / 64 mm |
| Highest left-front rod demand / joint strength | 84.7 / 103.4 kN | 86.3 / 103.4 kN |
| Total shell crush work / net rail work by +2.5 s | 21.8 / 30.7 kJ | 55.7 / 197.6 kJ |

Both struck-side hubs separated. The opposite wheels, link joints and all four engine mounts stayed attached. The table uses the free approach of `loop_benchmark/rail.py`, including its speed loss before the rail. These checks establish the sequence and energy partition. The available full-scale comparisons do not match this particular rail and assembly. The beam span response is quasistatic, one belt contour approximates the clamshell height range, and one dominant rim dent represents the lasting wheel damage.

### Solver and long-run audit

The former suspension-energy channel used a linear coil even at the bump stop and excluded the gas preload and anti-roll bar. It now integrates the force curve, including rising rate, both travel limits, the packer stop and bar preload. Constant gas force uses full extension as its energy datum. The garage wheel rate uses the derivative at the settled working point. When either drop link fractures both ends stop transmitting bar torque in the same step. Damper work uses the force fraction actually carried by loose or slipping attachments. Native checks compare analytic strain work, tangent rate and both end reactions after a 1 kN overload.

A positive diagonal can hide a negative principal moment. The engine checks positive definiteness before inverting assembled inertias, returns an invalid-specification error and retains the old car on failed pit work. Nonfinite track heights and initial coordinates are rejected. Post indexing uses the local segment scale and wraps before integer conversion even with large unwrapped lap distances. Near a singular garage measurement the API returns the existing geometry error. In the general material law, permanent deformation now includes work at the rising yield stress, and Miner damage stops at unity once the specimen fractures.

In the 30-minute standard fifth-gear cruise, speed finished at 36.87 m/s, fuel fell by 8.14 kg and oil reached 107.25 °C. All state fields stayed finite at the 30-second audit points, with no burst, separated joint or health loss. Time, distance, spin angle and cumulative work deliberately accumulate. The angular coordinates remain doubles. On the standard assembly braking and steering from 30 m/s for 1.5 s, halving the internal step from 0.5 to 0.25 ms changed final position by 3.33 mm and forward speed by 0.00328 m/s. Threshold fractures and secondary impacts can change the subsequent path. The test compares smooth-motion accuracy separately from the rail pulse and energy checks.

### Previous single-band six-car physics budget

`check_engine.py --game-budget` starts three standard and three drift assemblies with the game's trained drivers and fixed seeds. It times the native steps in 60 s of racing and reports total Python room time separately. The shortest distance was 1,621 m in all six runs below. Times are warm-cache process CPU seconds, on one core of the shared AMD EPYC 7702P.

| Linux compiler | Three physics timings (s) | Median physics (s) | Median entire room (s) |
|---|---|---:|---:|
| Clang 18.1, LLD, link-time optimization | 2.852, 2.940, 2.964 | 2.940 | 9.444 |
| GCC 13.3, link-time optimization | 3.456, 3.316, 3.266 | 3.316 | 9.977 |

On Linux x86-64 the wrapper prefers Clang when Clang and LLD are both installed. An explicit `CXX` selects the requested compiler. The build otherwise uses the platform C++ compiler. Both timing runs use the same physical step, contact laws and conservative bounds for skipping distant pairs.

With drivers in the loop, the largest final position difference across the six cars in a GCC/Clang repeat was 1.56 × 10⁻⁸ m. The largest velocity difference was 4.47 × 10⁻⁹ m/s, and the separation counts agreed. Long open-loop crash replays are sensitive to contact thresholds. On one frozen control trace the largest component difference grew from 5.92 × 10⁻¹⁰ m at 20 s to 1.62 mm at 40 s and 67 m at 60 s, with two joint separations differing. Use the same engine build for deterministic replays.

Sampling a native replay of the six cars' recorded controls and fitted joints attributed 27% of physics time to tyres, 26% to suspension links, 10% to body and rotor pose updates, 6% to spring and damper forces, 5% to the powertrain and 4% to engine mounts. The engine now shares immutable compound tables, reuses per-axle and per-mount-pair calculations, and rejects distant wheel-to-beam pairs before constructing their contact geometry. The pavement sine evaluation uses periodic range reduction and a short Taylor expansion. The sampled asphalt height difference against the direct trigonometric calculation was below 4 × 10⁻¹⁸ m. Wake sampling reads all car poses at the start of the same tick, so swapping car indices preserves the sampled wake.

The final Clang library passed 201 independent acceptance checks and 19 driving-feel checks. The independent six-car run took 2.90 CPU s, with 6.34 µs median world-copy latency. The local suite passed all 25 groups. The warning-as-error native mechanics, matter and engine fixtures passed under ASan and UBSan.

## Tyre contact, induction and shifts

The four optional control inputs after the selector are standing-water depth in metres at the FL, FR, RL and RR contacts. Race control must sample its water field at those locations on each control update. Four zeros select a dry surface. The wet build changes drainage capacity.

`World.car_tread_bands(i)` and C `car_tread_bands` report four corners × three strips (inner, centre, outer) × two values (surface °C, fraction worn). The existing tread temperature and wear channels report area means. Pit service preserves the strip histories, unintegrated heat and underlying layer temperature for retained rubber. It reports the new fill pressure immediately at the retained gas temperature. Replacing a tyre resets its layers. The turbo state and the release, target and timing of a shift survive service. The elastic-energy channel uses the operating carcass rate and its compressed depth.

An explicit zero for `intercooler_effectiveness` selects 0.70. For older Python producers that omit the field, the packer maps the legacy exchanger value. The packer accepts the earlier scalar-mount arrays with or without the exchanger extension. C callers must use arrays with the current spec layout.

### Calibration and limitations

Cold gauge pressure uses absolute pressure referenced to 293.15 K. Garage settling solves the mechanical equilibrium at the requested blanket temperature. The supplied cold vertical rate already includes inflation. The model scales its estimated 55% pneumatic contribution by the ratio of warm to cold gauge pressure. Three unilateral strips distribute normal load across the width. Inclination, transverse belt compliance under lateral force and pressure-induced crown determine strip indentation. A circular profile gives chord proportional to its square root. Each strip integrates an isotropic vector brush, with its own stress, temperature, sliding coefficient and abrasion. The displaced centre of pressure supplies the overturning moment. The strips share an in-plane slip vector and resolve their fore–aft aligning moments. This reduction omits variation of slip from yaw across the width. Pressure/load distribution and material coefficients refresh at 2 ms or after a 12% normal-load change. Normal force, shear, spin and accumulated sliding work update every mechanics tick. Skin heat and abrasion integrate the accumulated work every 2 ms. For an intact aerodynamic assembly, the solver also reuses the local aerodynamic wrench for up to 2 ms while rotating it into world coordinates on every impulse. A changed mass centre, impact or failed attachment triggers a fresh evaluation.

The 0.50 mm skin receives the rubber share of friction work by effusivity and conducts into a 3 mm tread layer. That layer exchanges heat with the carcass. Rolling hysteresis increases with the half-chord of carcass deflection. Strip work, local wear and surface temperatures have independent histories. Layer thicknesses, conductances, heat partition, crown and belt compliance are estimates. Surface temperatures average around the circumference. Optical flash temperatures and a measured compound master curve would need separate data.

The wet approximation uses 5 mm of contiguous base rubber and 30% void area in the remaining grooved layer. This distinguishes the garage's 5 mm dry and 8 mm wet stock, including tread loss. A partially flooded wedge supplies hydrodynamic lift, the balance of normal load supplies rubber shear, and displaced water supplies drag. Deep-water onset follows the Horne–Dreher pressure scaling. Directional tread channels, puddle evolution and pavement texture beyond the nominal drainage scale need further inputs.

Until December 2026 a drawn full-load curve calibrated the volumetric efficiency. Now the torque comes from the cycles in the cylinders; see "Engine, turbochargers and cooling" below.

The shift controller releases clutch capacity, selects the gear unloaded, and applies the requested fraction of the positive synchronizing speed difference through finite combustion torque. Re-engagement couples the actual crank and output speeds. A closed throttle adds negative pumping work. Caliper and cylinder-head joints now receive operating reaction estimates. The two banks each report one axial reaction from the firing envelope on a 86 mm bore. A failed bank receives no fuel. Leakage reduces the retained work, jacket heat and exhaust energy available to the turbine.

### Acceptance-test changes

- The pressure-adjuster comparison now scales the cold gauge-pressure difference by the blanket's absolute temperature divided by 293.15 K. The separate blanket comparison still uses absolute fill pressure.
- The local static-height check keeps the design-height assertion at the cold fill used to construct the reference radii. It also bounds the hot height rise between zero and the reduction in sag for a purely pneumatic spring.
- The shifter fixture observes release before timing reapplication. Its previous first sample above 10% also matched the old clutch while it was still disengaging. The expected catalogue time differences and tolerance are unchanged.
- The nine-minute feel test estimates the heat represented by the surface reading using a one-second diffusion depth. Using that temperature for an entire tread volume would overstate stored energy.
- The independent six-car CPU limit was tightened from 6 to 4 seconds, and the mixed-grid native limit from 5 to 4. New checks cover both inflation wear patterns, camber heating and cooldown, shallow and deep water, boost response and downshift engagement. Existing drift trajectory, skidpad, crash and recovery thresholds are unchanged.

### Bench observations from the tyre and induction work

In a fourth-gear garage pull at 7,250 rpm, acceleration was 4.642 and 5.601 m/s² at 0.80 and 1.16 bar. An 85 K blanket rise gave 71.42 kPa at the front and 72.87 kPa at the rear. With −0.06 rad inclination, a 0.7 s sliding stop heated the inner, centre and outer strips to 100, 86 and 70 °C. Two seconds after release they read 86, 78 and 69 °C. Zero, half and full downshift blip gave 3,706, 4,834 and 5,668 rpm before re-engagement, with minimum rear slip of −10.1%, −5.2% and −0.5%. For 0.56°, −1.33° and −4.09° front camber, lateral accelerations were 10.280, 10.327 and 10.306 m/s².

A separate locked-slip fixture held 25 m/s and fixed indentation, with abrasion disabled. The surface heated from 100.0 to 148.6 °C in one second and the longitudinal force divided by normal load fell from 1.063 to 1.046. After six seconds of free rolling an identical slip probe at 102.9 °C gave 1.067.

### Native build

The merged binding uses Clang by default on Linux x86-64 when installed, or the platform C++ compiler otherwise. An explicit `CXX` selects the executable. The single translation unit enables cross-file optimization without LTO. Linux links a shared object and macOS links a dynamic library. On a cache miss all translation units are compiled from the same source and schema snapshot. The cache key also covers the selected compiler, its resolved executable and version, architecture and flags.

### Verification on the incoming tyre and power branch

| Linux x86-64 release build, no LTO | GCC 13.3 (`c++`) | Clang 18.1 |
|---|---:|---:|
| Engine acceptance checks passed | 211 | 211 |
| Driving-feel checks passed | 19 | 19 |
| Tuning checks passed | 640 | 640 |
| Local `check_engine.py` groups passed | 20 | 20 |
| Six-car mixed grid, 60 simulated seconds, native CPU seconds on the same core | 3.558 | 3.280 |

Both mixed grids included three standard and three drift builds. The shortest run was 1,622 m. On the paired measurement the sibling hardware thread was busy 12.7% of the interval for GCC and 0.6% for Clang. Separate repeats on this shared host reached 4.239 s for GCC and 4.956 s for Clang. The 4 s assertion remains active. The mixed-grid and thermal-lap fixtures now perform the driver's usual pre-race calibration and set its driving-error seed. Previously, a compiler change could invalidate the learned driver data and the fixture would start on fallback estimates, sometimes retiring before the oil measurement.

The solid mechanics scenes, 58,067 matter checks, and native regressions passed ASan and UBSan with GCC 13 and Clang 17. The installed Clang 18 lacked its sanitizer runtime. Release builds reused the same cache file on an unchanged input and rebuilt after a source change, a compiler switch, and a version change at the same compiler path. The Apple toolchain was unavailable on this host.

The rail, bump and dynamics benchmarks completed, as did 29 assembly and 17 damage tests. All arena integration assertions ran against the real HTTP handlers with an in-memory transport and disabled model imports. The Linux runner lacked MLX, and the sandbox denied a loopback listener.


## Integrated game replay

The two branches share one four-element `mount_rate` in FL/FR/RL/RR order. The bracket coordinates `mount_pos[12]` and optional `intercooler_effectiveness` have separate offsets. Python accepts the preceding packed layouts and supplies defaults only for missing fields. The public tread-band and six-column joint reads both remain available.

**Assembly angle handover.** `spec.wheel_camber[4]` and `spec.wheel_toe[4]` are hub-face errors in **radians**, in FL/FR/RL/RR order. Damage in the assembly save is in degrees. Convert each damaged upright’s `camber` and `toe` on export in `assembly.py`; the independent garage consumer in `statics.py` must then read those spec fields directly. The C++ boundary performs no unit conversion.

**Balanced endurance.** `check_engine.py --endurance` uses the standard assembly, dry Nordschleife, production Balanced driver and the same tyres throughout. With the usual 39 L fill the car ran dry at 1,743 s. With 50 L in the standard 65 L cell it completed 1,800 s, 75.53 km and 288.6 km/h peak without an incident, burst or health loss. Peak FL/FR/RL/RR carcass temperatures were 133.7/133.3/156.2/156.5 °C. Their last-five-minute means were 132.6/131.8/152.3/152.7 °C. Fuel remaining was 7.13 kg. This extends the race lap limit for the test and keeps normal steering, gearbox, throttle, brakes and joint wear active.

**Loose parts.** A detached engine casting or panel meets the finite rail band between 0.32 and 0.81 m above the verge. Detached wheels also meet car hulls. A part may leave the assembly it was fitted inside before striking that car again. Other cars can be struck immediately. Impulses act on both the part and the struck assembly. The contact calculation books the lost energy. The casting uses half dimensions 0.28/0.23/0.32 m. Panel half dimensions of 0.71/0.04/0.30 m approximate the specified flat-panel inertia; individual clamshell meshes and rail post snagging are outside this model. A native test sends a detached engine into the beam at 10 m/s, verifies 1.2 m/s inward rebound, then repeats above the band. A second case checks momentum and heat for a loose panel striking another car.

**Why both struck-side hubs can still come off.** In the former rail calculation the 100 km/h replay broke the rear bearing after comparing 152.4 kN resultant (148.1 kN closing, 36.2 kN transverse) directly with a 144.74 kN shear rating. The whole contact force included the force accelerating the wheel. It also acted at the first touching point after a substantial arc had engaged. The new load path integrates unilateral indentation around the loaded arc. The attachment force is external force minus wheel mass times specific acceleration; the analogous moment balance includes the change in wheel angular momentum. A closed flange bears direct compression. The bolt group resists shear and the opening moment about the flange. The four M10 flange bolts are on a 56 mm radius, at 45° to the transverse axes. The group’s 144.74 kN shear rating corresponds to 241.24 kN direct tensile ultimate under the assembly’s 0.6 shear/tension rule. The parts catalogue supplies four grade 10.9 M10×1.5 bolts and a separate grade 8.8 M30×1.5 retaining nut. The nut’s group rating is 308.21 kN, so the flange bolts govern at both ends. The extra rear shaft nut clamps the shaft to the hub and provides no parallel attachment to the upright.

At 100 km/h launch speed, the standard car reaches its 25° rail at about 85 km/h. A 0.125 ms replay records front/rear hub separation at 42.2/147.6 ms. At rear separation the flange sees 62.5 kN closing, 10.8 kN shear and a 9.52 kN m overturning moment. The most heavily loaded bolt reaches the equivalent group demand of 145.4 kN. Both struck hubs also separate in the ordinary 0.5 ms replay. The front failure and deep corner damage agree qualitatively with the guardrail comparison; rear separation remains more severe than the usual reported result. The remaining uncertainties include the rim force–deflection curve, circumferential contact pressure, bolt-seat compliance, and continuous rail and post motion. The available local full-width crash reports concern rigid frontal walls. They supply no matched oblique rail load traces or rear bearing measurements that would justify changing the installed strength.

**Crash energy measurement.** `car_uprights` exposes the four upright support-body COM world positions, quaternions and wheel-separation flags. With a rigidly attached wheel the support is the combined body. In the independent fixture their centres coincide until the attachment opens. The rail acceptance fixture differentiates these poses with the same time stencil as the visible wheels. Previously, after separation, it placed the upright mass at the free wheel and added spin to a quaternion which already included it. At 342 km/h this overstated the residual by hundreds of kJ. The test uses separate body inertias and keeps its original work bounds. Ground impacts of free wheels and their unsupported uprights now deposit their dissipated work in the ledger.

The merged tyre changes the motion after a lower-front link breaks. Compared with the healthy car the toe excursion reached 2.62°, exceeded 1° in 15 of the 120 sampled intervals and ended at 0.92° at the arbitrary 1.2 s endpoint. The corner was still 51 mm up in travel, camber differed by 1.56°, forward speed had fallen an extra 0.335 m/s and the floor scraped in 107 intervals. The check requires at least 0.1 s above the original 1° threshold as well as the lasting camber and travel changes.

### Verification on the combined tree

| Check | Clang 18.1 | GCC 13.3 |
|---|---:|---:|
| Engine acceptance / driving feel / local test groups passed | 211 / 19 / 26 | 211 / 19 / 26 |
| Tuning comparisons passed, failed | 640, 0 | 640, 0 |
| Six-car independent copy median | 7.22 µs | 6.68 µs |
| Mixed six-car grid, 60 s of racing, one-core native CPU time (three runs) | 2.617, 3.015, 3.232 s | 3.445, 3.770, 3.664 s |
| Fastest native time / median native time | 2.617 / 3.015 s | 3.445 / 3.664 s |

The mixed grid used three trained standard and three trained drift drivers. All six moved at least 2,105 m. The physics, matter (58,067 checks) and native fixtures passed with warnings treated as errors and ASan/UBSan on GCC 13 and Clang 17. Clang 18 on this host has no compiler-rt sanitizer libraries. The reference measured 4.06 s to 100 km/h, 11.10 s to 200, 318.2 km/h terminal speed, 33.42 m braking from 100 km/h, and 1.076 g on the skid pad.

The game runs used unmodified `rail.py`, `bump.py`, `dynamics.py`, `crash.py`, `drift.py`, `slides.py`, `start.py` and `physics.py` with bounded process pools. All five non-drift modes finished two laps with zero incidents. Drift finished with eight incidents on both the incoming game and the combined tree. The drift build sustained 19° mean slip on the 25, 40 and 70 m skid pads. Of 51 real-circuit bend runs it touched the rail once, at station 11,648, on both builds. All 18 merged rolling starts were contact-free. A 10 m/s rear bump made no nose-ground contact.

The oil-patch benchmark saved 126 of 144 slides in each aid configuration on both builds. Among the unsuccessful recoveries, spins (including spin plus rail) increased from four to seven per configuration. The powered slides that reached the measurement window were all caught. These are replay counts; the speed range includes highly adverse disturbances.

The unchanged entry point `check_arena.py` cannot import the game server on this Linux host because MLX is absent. The sandbox also denies opening a loopback listener. All assertions in `check_arena.main()` ran with the actual Arena, garage, journal and unmodified Console/Handler class code, dispatching serialized HTTP requests and replies through in-memory streams. This covers room behaviour and request handling; the socket transport and inference stack still require an equipped host.

### Lateral strikes, link damage and garage handover

Previously a straight suspension rod had the same response in tension and compression until its joint slipped or tore. A point load on a nearly rigid rim could reach the bearing while all five rods still held their original lengths. Each rod now has a compressive column limit. When it buckles, the coupled five-link solve allows permanent shortening and redistributes the force in that same step. On unloading the rod remains attached, with a shorter unloaded length, lower tangent stiffness and lower remaining compressive strength. The current joints still supply the tensile ultimate. A rod torn at the catalogue’s estimated 0.5 rad half-kink ceases to constrain the upright. The engine identifies its outer connection as functionally separated.

**Assembly interface.** All link arrays use the existing `link_len` order, five links at each of FL, FR, RL and RR. Within a corner the order is lower front, lower rear, upper front, upper rear, toe. Two optional spec fields follow the old layout.

| Input | Units and default | Meaning |
|---|---|---|
| `link_tube[80]` | Per link [m, m, Pa, Pa]. An all-zero tuple selects standard chromoly. | Outside **radius**, wall thickness, Young’s modulus and yield stress. Fill from `parts.geometry.RODS`, `WALL[variant]` and `parts.materials.MATERIALS`. Standard radii 14, 14, 11, 11, 10 mm, 2 mm wall, 205 GPa, 700 MPa. Titanium has 2.5 mm wall, 114 GPa and 860 MPa. Straight rod-end compliance is inferred from the previous assembled axial rate. |
| `link_set[20]` | m, default 0 | Fitted permanent shortening. Supply the straight adjusted eye-to-eye length in `link_len` and the positive loss of length here. |

Read **`state.link_shortening[20]`** for the absolute positive loss of unloaded eye-to-eye length in metres. Read **`state.link_fractured[20]`** for a torn tube. Save the absolute value once, e.g. garage `harm.length = -link_shortening[i]`. When exporting `link_set`, remove the addition of `harm.length` to `link_len` in `Assembly.spec()`. Hand the native joint its end hardware limits when supplying explicit tube properties. The current assembly also contributes the tube stiffness and bending threshold to `members()` and can assign bending damage from joint slip. Applying those again to a tube whose bend the engine already retains would count damage twice. Independent bracket and bolt damage still uses the six joint readings.

For a new identical link call `world.car_respec(i,spec,links=[index])` with its fitted shortening (normally zero). Other links retain live damage. A changed `spec.link_set[index]` also updates that link. The C entry is `car_refit(w,i,spec,parts_mask,link_mask)`, bit `1u<<index` in the last argument. An infeasible refit returns an error and leaves the old car live. During refit the pose solver uses the surviving rods. A disconnected rod imposes no distance constraint. The existing respec calls remain available.

**Contact path.** Each rotating flange sector retains its own local fold. Ten spoke supports can dish under eccentric bending load, with elastic return until they yield. The normal force and moment equilibrium includes the web tilt, local flange, casing and rail compliance. The mounting moment acts about the bearing seat at 0.889 m on the standard axle. The closing side bears on the seat, then interface friction and the bolts share shear. The four M10 bearing bolts still supply 144.74 kN group shear ultimate. The body’s front clamshell, door/sill and rear clamshell load the rail at their own positions. An inward-moving wheel can also load the finite tub and axle spaceframe. Previously, extrapolating the main tub out along the rear axle produced a false moment at the bearing.

The visible rail supplies two pressed W sections with 2 m post spacing. Section inertia and plastic modulus come from the drawn profile, using estimated 2.7 mm sheet and 350 MPa yield. Adjacent spans share post deflection. The response uses an estimated 2.8 MN/m post support, three-hinge bending and the effective modal mass of the loaded sheet. The 48-sector lip assumes a 5 mm aluminium flange 17 mm high and 250 MPa yield. The equivalent rectangular spoke width is 35 mm, with thickness inferred from the 5.5 MN/m axial web rate. Material, spoke hardening, bush compliance, static-to-dynamic fastener strength and post foundations remain estimates. The garage mesh and catalogue give dimensions and bolt grades but no instrumented lateral force–deflection histories.

The rear wheel remains in contact with its own wheelhouse when its mounting separates. In the 200 km/h, 45° fixture it was pressing about 100 mm into the compliant representation of the spaceframe when the wheel came free. Removing that contact in one tick discarded roughly 37 kJ. Letting the frame unload against the free wheel closed the measured crash energy balance. Normal steel-edge work and shell folding are accounted separately from tangential heat. Deep local intrusion is still a lumped representation of structural compliance.

**Why the old 60 km/h replay stopped.** Replaying the incoming commit with the current standard build gave the reported 108° accumulated turn. At 11.025 s it had zero joint separations, zero brake and effectively zero throttle. The direct controls in `crash.py` coast after the first hit and bypass automatic backing. From that exact pose, 55% throttle in first moved the nose 0.05 m in two seconds. Reverse moved it 3.71 m and reached −4.01 m/s. The room retires a stationary car after 25 s. The physical wall constrained forward motion and the replay issued no recovery command.

In both the incoming engine and this one, the current Save fuel driver completes the thermal fixture in 532.45 s with oil at 106.1–110.2 °C. Its old assertion applied a hard-lap temperature floor to this lighter duty cycle. The hard Push lap retains its 110–130 °C mean requirement. Both modes now also check measured oil energy change against friction input, gallery exchange, thermostat opening and air-side heat rejection integrated over the lap.

**Exact-angle comparison.** Standard game assembly, straight approach on the benchmark road, gas released at first contact. The table uses the first two seconds following contact, 0.5 ms integration. Peak is the equivalent fastener-group demand including opening moment. Left-side secondary collisions are excluded from these columns.

| Approach | Peak struck hub, front / rear | Wheel and link outcome |
|---|---:|---|
| 100 km/h, 5° | 44 / 48 kN | Both wheels retained, zero permanent link shortening. |
| 180 km/h, 5° | 56 / 63 kN | Both wheels retained. Front / rear toe links shortened 0.4 / 4.2 mm. No tyre burst or separation. The garage restarted the car after the full replay. |
| 100 km/h, 10° | 41 / 64 kN | Both wheels retained. Toe links shortened 32 / 11 mm. |
| 100 km/h, 20° | 42 / 72 kN | Front tyre burst and front toe distorted. Both hubs retained. Rear upper and toe links tore. |
| 100 km/h, 25° | 94 / 114 kN | Three front links and one rear upper link tore. Both hubs retained. |
| 180 km/h, 10° | 146 / 72 kN | Front hub separated. Rear links bent. |
| 180 km/h, 20° | 122 / 148 kN | Rear hub separated and front links tore. |
| 180 km/h, 25° | 145 / 146 kN | Both struck hubs separated. |

At 10°, the 80, 100, 120 and 140 km/h cases had bent links and zero separations at two seconds. At 160 km/h one front upper link tore and both hubs stayed attached. At 0.25 ms the 180 km/h, 5° bearing peaks were 55 / 62 kN, and at 100 km/h, 25° they were 93 / 113 kN. The struck-hub outcomes agreed at both steps across the sweep. Residual bend is more sensitive (rear toe at 180 km/h, 5° was 6.4 mm at the half-step). Secondary impacts in the 180 km/h, 25° spin also broke a different number of far-side joints. There is no matched instrumented pulse or section-ductility measurement for this assembly. Rear link rupture at 100 km/h and a front hub loss at 180 km/h, 10° remain on the severe side of the proposed ranges.

**Native budget.** The trained three-standard, three-drift grid advanced 60 s and every car covered at least 2,105 m. On the final tree, three single-core native CPU measurements on Linux x86-64 were 3.545, 3.211 and 3.084 s with GCC 13 (median 3.211), and 2.788, 2.645 and 2.826 s with Clang 18 (median 2.788). The preceding batch on the same driving workload measured medians of 3.057 and 2.679 s, respectively. Both used the ordinary unity build without LTO. Apple hardware was unavailable. A sampled GCC driving trace spent 26% in the tyre routine, 24% in link assembly and the five-row solve combined, and 11% advancing the rigid-body rotations. The hot path reuses the rotor axis, evaluates the six independent entries of the symmetric inverse inertia, groups independent rod lengths for vectorization, and evaluates thermal-band updates separately at their existing cadence. Replaying identical game control samples in GCC against the incoming engine gave a maximum endpoint difference of 1.77 mm after 60 s across the six cars. The grid's 0.5 ms integration step and controller cadence are unchanged.

The 30-minute Balanced run reached 75.52 km and 288.6 km/h with zero bursts or incidents. The rear carcasses peaked at 156.1 / 156.4 °C and averaged 152.1 / 152.6 °C in the last five minutes. Engine health ended at 1.0. On the standard assembled car, `dynamics.py` measured 4.32 s to 100 km/h, 11.22 s to 200, 313 km/h top speed and 34.7 m to stop from 100. The separate reference fixture measured 4.06 s, 11.10 s, 318.2 km/h and 33.42 m.

**Game replay checks.** These were measured on the 12 m road; [the benchmark notes](../../loop_benchmark/README.md#races) have the current races. In the seed-1 two-lap distance races, the player finished Balanced, Push, Save fuel, Slow down, Protect tyres and the scheduled tyre stop with zero incidents. Drift finished in 1,167.0 s with six incidents. Replaying the incoming engine with the same game and seed gave 1,199.1 s and six incidents in Drift. The separate unseeded `physics.py` run had one Protect tyres incident, and Drift retired with four. All 18 rolling starts were contact-free. The drift build held 19° on the 25, 40 and 70 m pads. The 10 m/s rear bump gave no nose-ground contact. Recovery from the oil patch succeeded in 126 of 144 cases in each aid configuration. All 38 power slides reaching the measurement window were recovered in each configuration.

The standalone arena server still requires MLX and a listening socket. Its room, pit, radio, garage-lock, journal and profile checks passed through the in-memory request handler on this host.

GCC 13 and Clang 18 each passed 211 engine checks, 19 feel checks, 28 local test groups, 640 tuning checks, the mechanics scenes and 58,067 matter checks. Both local suites completed within 50 s. The native fixtures and both laws suites passed ASan and UBSan on GCC 13 and Clang 17. Normal and sanitizer fixtures compiled with `-Wall -Wextra -Werror`.

## Apple Silicon handoff

**Native build.** The game uses C++17 and a C interface of pointers, 32-bit integer IDs and binary64 arrays. The four schema sizes are compile-time checks. Python makes unaligned input arrays safe before passing them to C. The translation units use double precision throughout. Plain `char` carries text or file bytes, and the character-classification call converts to unsigned char. The audit added explicit headers for integer offsets, iterators, limits and utility functions. The production library needs no filesystem library, SIMD intrinsics, OpenMP, LTO or third-party dylibs. The native test program uses C++17 filesystem.

**Arithmetic and replay.** Both the game and native checks pass `-ffp-contract=off`. A multiply followed by an add rounds twice, including on arm64 where fused operations are readily available. This keeps the selected arithmetic independent of instruction selection. In a same-core Linux comparison, two uncontracted runs took 3.41 and 3.29 native CPU seconds; allowing within-expression FMA took 3.27. The same binary and controls should replay deterministically. Darwin and Linux math libraries can still round transcendental functions differently, and small differences can change later contact, shift or steering decisions. Compare physical observables across architectures. The screw chart was measured again with this setting. A slow reverse on grass exposed a fixed nine-second recovery timeout. The driver now allows extra time if the rear has moved at least a metre away from the rail.

**Loader and update.** The Darwin build uses `-dynamiclib -arch <Python architecture>` and a stable install name. Python opens the fingerprinted dylib by absolute path. It needs no custom runtime search path. Rosetta Python requests x86_64 and gets its own cache entry. The native Apple linker ordinarily ad-hoc signs a new arm64 image. The game publishes its finished file by rename and never rewrites signed bytes in place. A per-build file lock lets simultaneous hosts share one compile. A dyld error includes the library path, architecture and original diagnostic. To inspect it on the Mac use `file`, `otool -L` and `codesign --verify --verbose` on that path.

**Offline checks.** All 14 native translation units passed Clang compilation or syntax checks on x86 Linux. They also passed arm64 Darwin syntax checks using the host GNU C++ headers with LP64 C declarations. The production sources generated an optimized arm64 Mach-O object. A separate SDK-free arm64 C probe linked a Mach-O dylib with the intended install name, an ad-hoc signature and distinct multiply/add instructions. These checks cover code generation and C layout. Apple clang, Apple's libc++, SDK headers, dyld loading, Gatekeeper and real Metal inference need the owner's machine. Two Linux processes cold-built and loaded one library from a path containing spaces and accented letters. The launcher tests cover an earlier host, another service on 8081, a stalled service, a matching host and a broken existing environment.

**Built-in driver.** Compared with `a0d5811:loop_transformer/race_server.py`, the split keeps the two camera visits, two language visits, six strategy probabilities, five bend probabilities, early steering/strategy callbacks, delayed private updates and bounded text generation. Under the same synthetic checkpoints, the old and new decision paths produced identical predictions, modes, replies, learning counters and callback sequences for camera-only, push, speed-report and automatic-report requests. Weather enters the radio prompt. Pit and drift confirmations now describe the command the room actually accepted. Paused or finished frames skip private updates. A production-handler test exercises the split in a spawned interpreter with synthetic checkpoints, real frame decoding when Pillow is installed, both 7B passes, the real radio selector and SQLite private weights. In a six-car rain practice the clock advanced 0.450 s and the manager received 24 snapshots during a 500 ms worker GIL hold. The same test covers chat and a cancelled stream. Metal kernels, real weight loading and the quality of generated replies require the Mac.

**Base M1 estimate.** On the Linux EPYC 7702P, one mixed six-car room used 7.12 CPU seconds for 60 simulated seconds, including 3.06 seconds of native integration. That is 0.12 of one core before browser requests. With the test machine under other load, the same native check took as much as 4.54 CPU seconds and crossed its four-second test budget. In a separate run, an eight-car live room with eight polling clients used 0.19 cores outside integration. As a planning estimate, doubling the Linux per-step costs would put the six-car simulation at 0.24 of a core and a polling host around half a core. The browser renders separately and shares GPU time and unified memory with Metal. The archived cacheless Mac run measured a 297 ms warm median camera frame and 4.3–5.4 s for two spoken replies. If the base M1 and browser together take one to three times those durations, expect roughly one camera decision every 0.4–1.0 s including the page's 100 ms gap, and roughly 4–16 s for similar replies. The steering controller runs at 40 Hz throughout. Nine billion nominal 4-bit parameters alone occupy about 4.2 GiB before quantization metadata, temporary tensors, graphics and macOS. Memory pressure can exceed these timing estimates, particularly on an 8 GB machine. Browser frame rate and base M1 inference throughput were not measured here. The owner's checks are a moving race clock, a rising camera count and a simulation delay that stays level. [Archived cacheless timings](../../loop_benchmark/private_live.json) · [Five-minute Mac check](../../CHECK-ON-MAC.md)

### Normal driving on the Nordschleife

Measurements below use the standard garage assembly, including the tube sections and end hardware from assembly 4e43129 and the game snapshot df29555. `check_handling.py lap` runs the game Room and its own Balanced driver, seed 1. The other experiments use the same assembled parts, joint settings and game track with prescribed controls for repeatability. The level terminal-speed comparison uses a flat plate. Gaps are bumper-to-bumper. Run individual groups with e.g. `python3 loop_transformer/engine/check_handling.py following terminal`.

#### Following and passing

Previously one constant-width wake cut drag, stopped abruptly at a lateral offset of 1.8 m and left all cooling flows unchanged. The new field conserves the longitudinal momentum removed by the leading body. Its width grows downstream and its strength falls continuously across the lane. The nose inlet and high rear surfaces sample different heights. Radiator, oil cooler and disc duct flows use the inlet deficit. Alternating lateral velocity uses a bluff-body Strouhal number of 0.18 and convects downstream. Door pressure alongside uses the near field of a doublet and Bernoulli pressure over an estimated 0.45 m². Side force reverses with passing side.

| Clear gap | Level terminal speed (gain), km/h | Döttinger Höhe peak (gain), km/h | Drag at 200 km/h | Total / equivalent front downforce | Oil cooler conductance | Peak lateral acceleration in the steering test |
|---|---:|---:|---:|---:|---:|---:|
| Solo | 313.39 | 301.58 | 1,307 N | 1,913 / 504 N | 80.8 W/K | 1.150 g |
| 10 m | 316.91 (+3.52) | 307.84 (+6.26) | 1,123 N | 1,674 / 395 N | 76.7 W/K | 1.144 g |
| 20 m | 315.50 (+2.11) | 305.63 (+4.05) | 1,197 N | 1,765 / 447 N | 78.7 W/K | 1.147 g |
| 40 m | 314.37 (+0.98) | 303.48 (+1.90) | 1,257 N | 1,844 / 481 N | 79.9 W/K | 1.150 g |

The straight comparison starts at 260 km/h and stops at station 19,200 m. The level pull lasts 140 s. A pace car with the same external geometry, longer gearing and higher available torque holds the requested gap to within 0.02 m in the measurement window. At 10 m the front downforce loss is 22%. The measured grip loss is about 0.6% in a 0.45 s, 0.060 rad steering input at 200 km/h. Tyre load includes the static weight. Moving 3 m off-centre at 10 m cuts the inlet deficit from 5.50 to 0.43 m/s. At 2.6 m centre-to-centre abreast the lateral attraction is about 322 N on either side.

Published comparisons bracket the clean-air result. The McLaren 600LT is rated at 328 km/h and 100 kg downforce at 250 km/h (about 64 kg at 200 with constant coefficients). The Porsche 911 GT3 RS (992) produces 409 kg at 200 km/h. The standard assembly gives 195 kg at 200. Watkins & Vino, *The effect of vehicle spacing on the aerodynamics of a representative car shape*, JWEIA 96 (2008), measured the dependence on separation for bluff bodies. No matched tandem wind-tunnel map, duct-flow survey or lateral-pressure measurements for this build are available here. The spreading rates, effective intake heights and buffeting amplitude remain estimates. Multiple wakes use the strongest coherent deficit. [McLaren 600LT](https://cars.mclaren.com/en/legacy/mclaren-600lt) · [Porsche 911 GT3 RS](https://www.porsche.com/international/models/911/911-gt3-rs/911-gt3-rs/)

#### Road and suspension

**Local width.** `world_new_road` takes half the tarmac width, the distance of each rail and the width of the concrete lane per station, linear in between. The Nordschleife brings its measured values (`race/width.json`, built by `tools/build_width.py`). Without them a road is 12 m wide with rails at 10 m, so all earlier laboratory rings are unchanged. The crown, kerbs, verge and banked lane are placed from the local tarmac edge. The rail is a plane through its local distance whose normal follows the local direction of the rail, not that of the road. `test_road.py` compares a rail that closes in at .1 rad with a road that turns away by .1 rad: both push a 30 m/s car inwards by 2.9 m/s and slow it by 1.7 m/s within 0.2 s, with a difference of .01 m/s.

The drawn kerb in `race/world.js` rises through 28, 60 and 72 mm before dropping through 45 mm onto the verge. Previously the contact surface was a 0–48 mm sine wave along the kerb. Contact now follows the drawn transverse sections, including the road crown and block joints. The assumed joint relief is 3 mm at 1.5 m spacing. The two pavement roughness components have amplitudes 0.90 and 0.45 mm. At Hatzenbach, 108 km/h, the loaded wheel peaked at 12.58 kN on the kerb and 5.55 kN on the adjacent asphalt. Peak body roll rate rose from 0.027 to 1.06 rad/s.

The bundled centre-line elevation was smoothed over 68 m. In the sampled crest and dip sectors the native surface restores the 16–32 m Gaussian band from the game’s terrain raster. It excludes the Quiddelbach bridge deck, since the raster measures terrain under the bridge. These are terrain-supported wavelengths, not a laser survey of the pavement. Main and small Karussell concrete lanes use 30° and 16° maximum crossfall with 64 m transitions. The banked part is the measured concrete lane, 3.1 m wide in the Karussell and 3.5 m in the Mini-Karussell. It begins .7 m inside the tarmac edge and the road above it is level. The outer verge and level bypass retain their own height. `world_ground(x,z)` returns the physical height in m. For the renderer, the native correction to the centre profile is the second result of `_nord_surface(circuit)`. The transverse elevation correction is abs(b) × clamp(sign(b) × right_offset, −5.5, 0), for signed crossfall b from the first result. The existing drawn mesh does not yet apply these two corrections.

| Named section | Minimum / maximum summed tyre normal force, kN, seed-1 lap |
|---|---:|
| Quiddelbacher Höhe | 12.0 / 24.9 |
| Flugplatz | 1.59 / 24.1 |
| Fuchsröhre | 13.0 / 28.8 |
| Karussell, including the lip crossing | 1.05 / 41.4 |
| Pflanzgarten | 11.3 / 20.8 |
| Sprunghügel | 13.5 / 21.6 |

The modelled centre profile has vertical curvature −0.00127, −0.00339 and −0.00210 m⁻¹ at stations 2332, 2868 and 14992 m. Gravity alone gives crest take-off speeds √(g/|κ|) of 317, 194 and 246 km/h. Fuchsröhre at 4736 m has +0.00207 m⁻¹, which adds 0.91 g at 237 km/h. Aero and suspension change the contact loads.

The stock driver finished the 20.832 km lap in 492.0 s with zero incidents. No game-tick sample in those sectors had all four loads zero. The minimum at Flugplatz was at 194.3 km/h. On a controlled 1.9 s approach at 185 / 220 / 250 km/h the four-contact airborne times were 0 / 99 / 587 ms and subsequent load peaks were 22.8 / 25.0 / 35.4 kN. The last two figures count all unloaded intervals in that window. The car can leave and regain contact without a scripted jump. In a steady 32.82 m radius curve at 70 km/h, 30° banking gives N/mg = cos β + v² sin β/(Rg) = 1.45 and a required friction ratio of 0.36, against 1.17 on level ground. The transient lip peak includes suspension dynamics. No matched four-corner onboard load trace was available. The asset limits confidence in short bumps and the exact point of take-off.

#### Surface, heat and driver aids

A real-course off-line patch now loses up to 6.5% of interfacial strength outside the locally swept band. The clean band follows the game’s stored line. The grass root mat caps available shear with cohesion plus normal load times tan φ. Water reduces cohesion and internal friction. Compaction consumes bearing pressure times the swept volume. A separate film on each tyre deposits over a 3 m travel length on grass and clears over 38 m on pavement. Those lengths, 65 kPa mean bearing stress and the properties of the root mat are estimates. The earth is filled up to the tarmac and to the back of the kerb and falls away by 12 % to 40 mm below the edge; German verges are built with 6 to 12 %. Before, the tarmac ended in a step of 40 mm and the kerb in one of 95 mm, and a low car that had left the road could not climb them. Traction control lets the tread run ahead by 1.4 m/s at least (estimate) and trims the clutch together with the throttle, since the clutch is metered for tarmac. This test uses 1 mm water for saturated grass.

| Surface at 90 km/h | Mean braking deceleration |
|---|---:|
| Straight, on line | 11.23 m/s² |
| Straight, offset 4 m | 10.96 m/s² |
| Grass, dry | 5.12 m/s² |
| Grass, wet | 2.40 m/s² |

A return to the asphalt reduced cover from 99.9% to 5.3% over 112 m (4.55 s). The previous grass coefficient was independent of moisture. Custom five-column tracks have no soil survey or racing-line data. The production Nordschleife attaches the extra surface data after matching the actual centre line, height and curvature. Generic ground-vehicle scaling and limitations follow Wong, *Theory of Ground Vehicles*.

Newly fitted discs start at ambient 20 °C. Grid discs equilibrate in the wheel enclosure before release. With a blanketed 80 °C rim the disc starts at 23.5 °C. The garage blankets still determine the temperature of fresh tyres and their gas. From the game’s rolling grid, the unblanketed standard took 30.2 s for the first kilometre, finishing at 36–38 °C tread and 1.48–1.54 bar gauge. With the usual 80 °C blankets it took 27.7 s and reached 82–87 °C and 1.96–2.03 bar. Disc temperatures after the kilometre were 112–138 °C across the tests. Both use the catalogue pad friction curve.

Carcass heat rejection previously omitted both exposed sidewalls. The model now puts 4 mm of rubber in series with the rotating-disc convection film across the exposed annular area on both sides. An aluminium rim node absorbs rotor radiation and rejects heat through its exposed barrel. Only the bead contact conducts heat into the casing. See Incropera et al., *Fundamentals of Heat and Mass Transfer*, thermal resistance and rotating surfaces. In a 30-minute hard Balanced stint the assembled car covered 75.83 km, with zero incidents, zero bursts and full engine health. Rear bulk temperatures peaked at 106.5 °C and averaged 101.5 / 101.8 °C in the last five minutes. The earlier run reported 152.1 / 152.6 °C. A 1.4 s power slide dissipated up to 90.6 kW at one patch and raised the hottest mean tread to 100.4 °C. The three-band solver reduces hot interfacial strength and advances pressure from gas temperature. It models overheating and abrasion. Grain nucleation and loose rubber pickup from other competitors are outside this material model.

The following comparisons use identical initial states on the game track and direct controls, with the road gradient common to both branches. The aid relationships follow Bosch, *Automotive Handbook*, and the load-transfer and friction-limit arguments in Milliken & Milliken, *Race Car Vehicle Dynamics*. There are no matched pressure or torque traces for the catalogue controller.

| Experiment | Result |
|---|---|
| Brake from 160 km/h for 2.2 s | ABS pressure cycles 11.4/s, minimum valve fraction 0.485 and final speed 71.2 km/h. With ABS disabled the wheels locked, speed was 75.8 km/h and the front tyres acquired 0.13 / 0.12 mm flat spots. |
| Launch from 11 m/s in first, 1.5 s | TC made two torque reductions, reaching 0.12 of requested torque. Mean absolute driven slip fell from 0.147 to 0.074. Initial peak slip was about 0.41 in both trials. |
| Fixed steering at 30 m/s, 0.4 s after equal initial cornering | Power / lift / 25% trail brake gave front load shares 36.9 / 43.6 / 48.3% and yaw-rate magnitudes 0.146 / 0.183 / 0.229 rad/s. |
| Closed throttle at 32 m/s | Third at about 7,000 rpm gave −1.40 m/s², fifth at about 4,560 rpm gave −0.95 m/s². |
| Open throttle in third | Boost rose from 14.8 to 78.9 kPa gauge, reaching 90% of the rise in 255 ms. |
| Command third to fourth under power | Longitudinal acceleration ranged from −0.87 to +7.30 m/s² (2nd and 98th percentiles during 0.5 s). The interruption and recovery use the existing clutch and shaft model. |

Flat spots now remove support at the worn material phase. Sliding work sets depth on a local footprint. Up to 24 angular sectors retain distinct cuts. The geometry gives both reduced support radius and the tangential lever of the chord edge, which produces vertical velocity and reaction torque once each revolution. New tyres clear the cuts. Existing tyres retain them across unrelated garage work. The disabled-ABS run produced 0.116 mm peak runout, a 372 N load pulse across 1 ms and a wheel frequency of 9.7 Hz. The abrupt chord edges and circumferentially averaged heat are approximations.

**Driver handover.** At 20 / 40 / 70 m/s the freshly learned standard lateral limits changed from 10.197 / 10.276 / 10.615 to about 10.193 / 10.277 / 10.615 m/s². Braking limits changed from 11.682 / 11.806 / 11.681 to 11.575 / 11.566 / 11.302 m/s² on the standard grid setup. These probes use the incoming engine and the changed engine against the same updated assembly. The dry learning pads are level. The local crest, wet turf, wake and concrete lip still matter on the circuit.

#### Signals for the page and sound

Every four-entry array is FL, FR, RL, RR. All additions are at the end of `state.def`. There are no new setup fields.

| Event | State to read |
|---|---|
| Kerb strike | `kerb_load[4]` is peak normal load in N on a kerb since the last `world_step`. `surface[4]` gives the current material (0 asphalt, 1 kerb, 2 grass). |
| Scrub and grass | `scrub_power[4]` gives instantaneous irreversible patch shear power in W. Combine with `slip_ratio`, `slip_angle`, `surface` and `soil_cover[4]` (fraction of contaminated contact). |
| Flat-spot vibration | `flat_depth[4]` is the deepest cut in m, `flat_phase[4]` its material phase in rad, `flat_runout[4]` the current loss of support radius in m. Wheel-order frequency in Hz is abs(`spin_speed`)/(2π). Current runout can pass between render frames. |
| Turbulent wake, side draught | `wake_speed` and `inlet_deficit` give longitudinal deficits in m/s. `wake_buffet` is signed transverse air velocity in m/s. `side_draft_force` is lateral door attraction in N, positive car-left. `aero_force[3]` and `aero_moment[3]` are in body axes, N and N m. `axle_downforce[2]` gives the front/rear equivalent vertical panel loads in N, excluding the drag moment. `oil_cooler_ua` is conductance before the thermostat in W/K. |
| Bottoming and scraping | `stop_load[4]` is the peak transmitted extra stop force at the suspension motion ratio, N over the last step. `world_scrapes()` supplies hull contact point, slip speed and normal force for metal-on-ground effects. |
| ABS and TC | `abs_fraction[4]` is the modulator opening, `brake_pressure[4]` the resulting caliper pressure in Pa, and `tc_fraction` the permitted fraction of engine torque. |

#### Installed hardware, wheelhouse and loose bodies

The release garage supplies the end hardware, tube section and optional installed preload separately. The earlier calculation treated an explicitly supplied tube and nominally rigid clevis pins as the entire transverse load path. A double-shear pin now first yields under the distributed eye load, then carries membrane tension at larger deflection. The two pins share plastic travel in series. The hub includes tilt of the hollow stub, both bearing rows and the alloy carrier. Tube collapse uses the fully plastic thin-annulus bending capacity under axial compression. Pin diameters (12/14 mm), eye width (22 mm), bearing preload and carrier section are installation estimates. The nominal elastic rod rate still includes the end seats.

The wheelhouse formerly switched on whenever a link had any permanent set. That made its frame boxes obstruct legal steering. Contact now accounts for the lower-arm swing, steering sweep, the 390 mm liner radius and displacement or tilt beyond the available envelope. At steering 0.30, 0.40 and 0.64 rad the intact car averaged 2.101, 2.080 and 1.914 m/s during the walking-speed test. With the front-right rod shortened by 0.1 mm it averaged 2.101, 2.081 and 1.915 m/s. The out-of-position shoulder and metal flange can still reach the frame. Elastic energy remaining as material exits the contact patch relaxes locally in the liner.

Previously an uninflated tyre instantly lost 31% of its free radius. This unloaded the corner and could feed an artificial impulse back through the steering links on recontact. With a puncture the shoulder retains its unloaded geometry, the unpressurised casing folds, and the compressed tread can bottom against the flange. A new bead opening discharges through the gas-orifice law. The assembled front-left flat carried 1.69 kN after a 2 s slow manoeuvre and 1.51 kN from a 34 m/s entry. In both cases link 4 retained 0.0000 mm of permanent set. The loss-area estimate and the collapsed radial rate still need flat-running tyre measurements.

The detached wheel samples ground at its own station. Its rail is a finite 80 mm band with two faces and a swept crossing check. No impact is charged to its former car. The regression puts the wheel 268 m down-track from its owner on a different elevation and exercises the back of the rail. On the df29555 release-room replay the largest detached-wheel spin energy was 25.2 kJ at 171 rad/s, down from the reported 10¹⁴ J.

| Entry speed and angle | Front / rear struck hub peak, kN | Separated hubs | Front / rear toe-link set, mm |
|---|---:|---|---:|
| 60 km/h, 25° | 47.2 / 63.5 | neither | 42.7 / 8.4 |
| 60 km/h, 45° | 139.2 / 51.9 | neither | 35.7 / 0 |
| 60 km/h, 90° | 146.5 / 145.1 | both | 59.3 / 34.6 |
| 100 km/h, 5° | 41.0 / 52.1 | neither | 0 / 0 |
| 180 km/h, 5° | 52.4 / 65.8 | neither | 0 / 7.5 |
| 100 km/h, 10° | 42.3 / 58.9 | neither | 19.9 / 13.8 |
| 100 km/h, 20° | 78.7 / 77.2 | neither | 57.1 / 64.8 |
| 100 km/h, 25° | 90.4 / 85.0 | neither | 59.3 / 61.6 |
| 175 km/h, 25° | 116.0 / 86.2 | neither | |
| 180 km/h, 25° | 138.1 / 145.2 | rear | |
| 195 km/h, 25° | 148.2 / 145.2 | both | |

The last three rows are measured with `-ffp-contract=off`, as the game is built. At 180 km/h the front hub sits within 5 % of its strength, so another compiler setting can also take it off.

These are free approaches with the installed standard fasteners. At 100 km/h, 25°, halving the outer step gave 88.6 / 82.6 kN. The rear stayed well below 144.74 kN ultimate. At 60 km/h, the initial normal kinetic energy per kg at 25° / 45° / 90° is 24.8 / 69.4 / 138.9 J. A 60 km/h square blow has more normal energy per kg than a 100 km/h, 25° oblique hit (68.9 J/kg). The rear can be badly damaged on the secondary strike. No instrumented bearing loads or separation probabilities for this installation were supplied.

`World.car_respec(..., links=[i], joints={end: values})` applies replacement ends before the linkage solve in one transaction. A joint accepts four hardware values or six including clamp and breakaway in N. Invalid geometry leaves the installed components intact. `rail_set` (m) and `rail_broken` describe the nearest bay on the car’s side. A localized permanent fold that would extend a 2 m span by 20% exhausts its estimated ductility. `coolant_leak_area` gives equivalent damaged core opening in m². `coolant_remaining` gives fluid left in kg. The front exchanger sits at z=2.12 m in the garage model; penetration through its 55 mm thickness opens channels, with leakage set by head, pressure and orifice area.

#### Loose hardware under ordinary loads

The turbine inlet flange sees exhaust gauge pressure times the port area. When this exceeds installed clamp, exhaust escapes through the perimeter times the open gap. The compressible-orifice mass flow bypasses the turbine. Its enthalpy goes to the engine bay, with an estimated 8% absorbed by the block. `exhaust_leak_flow` (kg/s) and `exhaust_leak_heat` (W) expose the hot jet for sound and effects. The equivalent 46 mm port, gasket lift stiffness of 0.2 MN/m and heat interception fraction are installation estimates. A functioning wastegate can compensate while turbine power is in reserve.

A floating disc first transmits friction at its hat. Beyond breakaway, its inertia and the pad torque determine when the bolt reaches the side of its hole. The pitch radius estimate is 82 mm. This produces a delay in torque on engagement or reversal. A brake applied steadily in one direction seats the bolts. Axle roll resistance now takes up the two link clearances and mount clearance before loading the bar. Damper eye clearance shifts the seat, then the hole supports the nominal spring and damper rates. Detached eyes still remove support. The stored-energy and garage rate calculations use the same seating geometry. `audit_springs` checks a 2 ms clearance crossing, bar take-up, seated damping, hot exhaust leakage and the resulting change in shaft acceleration.

#### When the engine hears of a loss

In the tick in which the game finds it. The engine itself drops joints and loose parts at once. The game (`Room::wear` in game/room/parts.cpp) reads the parts of a car in the tick in which one falls off, and otherwise once in eight ticks (0.2 s). It finds what was shaken loose, worn or torn, works out what the car is like without it (power, brakes, cooling, seals) and hands that to `car_adjust`. Only the oil films of parts that have aged are solved in steps, one bearing a tick, and are taken in when all are done.

**A pit stop.** The crew works in C++ (`game/room/crew.cpp`), a little in every tick, while the others race on: at most one law (an oil film, a cylinder) and 1,000 steps of letting the car down in a tick, for at most two cars. The numbers are those of the parts that leave the box, so nothing is left out or guessed. If they are not ready when the work ends, the car stands in its box until they are. What the engine burns and wears meanwhile counts when the car leaves. Whatever happens to the car in its box (a hit, a switch) lets the work begin again; after the third time in a row it is let down in one go, so that a car whose loose parts never hold still can leave. `car_refit_ahead` lets the new car down beside the old one, `car_refit_whole` puts it in its place. Both together give the same bits as `car_refit_whole` alone, which is what a tape does when it drives the moment again.

**Ordering a race.** New cars are let down side by side (`cars_ahead`), and the last 24 are kept by their specification and air: the owner's car is placed twice. The inspection before a race asks C++ for the specification and leaves out all that only warns.

#### Game integration and numerical cost

On the 12 m road the Room completed the standard single-car Balanced lap in 491.97 s. The standard and drift configured steady circles remain distinct. The drift build held 19 ± 2° at 25 m radius and 19 ± 3° at 40 m. In an earlier two-lap six-car run against game b6f5a8e all six finished the five road-driving strategies. The Push player left the road once at Spiegelkurve. The separate Drift strategy recorded four off-track excursions.

Of the 24 recovery scenarios on df29555, 22 regained speed. Both misses started at 900 m on the shallow approach to the right shoulder, with and without traffic. The incoming engine recovered from the same case. The changed car burst its right-front tyre without losing a hub. After it slowed below the recovery controller’s 0.7 m/s threshold, its yaw pointed back toward the track. The controller requires outward yaw above 0.06 rad or an angle across the road, so its jam timer stayed at zero. After 25 s at low speed the Room retired the car. From the same state five seconds after handover, manually selecting reverse moved it back 3.80 m in 3 s and it reached −2.57 m/s. First gear with 40% pedal and 0.12 rad steering moved it forward 3.42 m. This is a reproducible case for the race agent.

The solver retains a 0.5 ms normal mechanical step. The three-strip patch computes the same nondimensional brush integral with a cached inverse breakaway coefficient. The discs receive friction work each step. Slower convection and rim radiation advance with the 8 ms surface-thermal update, using accumulated inlet air travel. The hottest functions in the sampled six-car run were tyre dynamics (26%), link assembly and its five-row solve (22% together), and engine mounts (8%). The tyre film and rotor temperature nodes have much longer time constants than the thermal update.

GCC 13 completed the six-car, 60 s acceptance circuit in 3.253 CPU s. In the actual Room with three standard and three drift builds, three consecutive final runs on the same physical core used 3.397, 3.355 and 3.351 CPU s inside `world_step`. All six travelled at least 2,126 m. Median physics cost was 3.355 s against the 3.300 s target. The complete Room used 7.31–7.41 CPU s. Under higher shared-host load the same mixed run reached 4.97 s, and some independent timing checks exceeded their 4 s limit. Separate GCC 13 and Clang 18 runs each passed 211 engine checks, 19 feel checks and 640 tuning checks. Both native sanitizer runs passed (GCC 13 and Clang 17, ASan and UBSan), including the mechanics scenes and 58,067 material checks. The arena integration check used its in-memory HTTP transport.

### Absolute performance, clutch and catalogue

The original garage had a 540 N m design vertex at 6,000 rpm but sampled it as 533 N m. Interpolation through the post-limiter cut also gave 317 N m at 9,000 rpm instead of the design value of 410. The fixed 16-point table now includes every design vertex. Valve float uses the fitted spring and rod ceiling. Fuel cut uses the ECU setting. Fuel-system demand and the garage's nominal full-boost figure use absolute manifold pressures. The previous half-plus-half gauge-pressure formula agrees only at the reference setting.

The assembled hot engine formerly lost power and arrived with damage just from selecting boost or a pulley. The static knock penalty duplicated the running end-gas model. Compression ratio now changes compressed temperature and pressure as T ∝ r⁰·³⁵ and p ∝ r¹·³⁵ relative to the calibrated standard chamber. Spark trim changes the duration of the end-gas exposure. The highest firing compression ratio sets the common timing correction. Physical assembly damage, heating, gasket leakage and fuel cut still operate. The light crank pulley changes inertia. Crank torsional fatigue remains unresolved. The underlying autoignition and efficiency maps are estimates. See Heywood, *Internal Combustion Engine Fundamentals*, and the induction and combustion entries in [LAWS-matter.md](../physics/LAWS-matter.md).

In a third-gear pull the old clutch appeared to slip by 265, 133 and 66 rpm as the internal step was halved twice. The shaft loaded the shared gearbox inertia after the clutch had already been solved. The coupled impulse solve includes both loads and the forward/backdrive mesh efficiency. The same three runs then differed from synchronous axle speed by about −1.8 rpm, consistent with changing elastic twist. First-gear clutch feedforward uses the driven contact loads, loaded radii, target slip and available crank torque. Reserving I Δω/τ for engine spin-up prevents an unstaged large-turbo build settling near 1,700 rpm for over a second. The clutch clamp and air request retain finite actuator times. With TC enabled, hold brake and throttle above 80% in first gear below 0.5 m/s to stage, then release the brake. Gas-only and staged launches are measured separately.

At combined slip the old patch applied both components along the slip direction even when the two shear stiffnesses differed. Each adhered strip now supports its own longitudinal and lateral trial stresses. The sliding part opposes local sliding velocity. A direct spatial quadrature checks force and moment with unequal moduli. The catalogue's dry friction, load sensitivity and breakaway-to-sliding drop are retained. See the shared-inertia and brush equations in [LAWS.md](../physics/LAWS.md) and [LAWS-matter.md](../physics/LAWS-matter.md).

The previous assembly sent ceramic-rotor heat capacity as an iron-equivalent mass. A loose hat then had the inertia of that fictitious mass, and hot wear always deducted iron at 7,200 kg/m³. The new assembly sends the remaining physical rubbing-ring mass, density and specific heat separately. Rotor thermal capacity after wear is (m − 2ρAΔd)cₚ. The lining's installed wear coefficient now scales its Archard term. The new track lining uses a published average of 0.54 over 200–850 °C on iron. Cold bite, wear rate and performance beyond that window are estimates. Fitting this lining to a ceramic rotor has no matched material-pair data. [Ferodo Racing DS3.12](https://www.ferodoracing.com/products/car-racing/racing-brake-pads/ds3-12/)

| Appended spec field | Units, order and fallback |
|---|---|
| `compression_ratio[8]` | Geometric volume ratio in firing-cylinder index order 1–8, dimensionless. Zero marks an absent or unspecified cylinder. If all are unspecified, use 9.8. |
| `spark_trim_deg[1]` | Crank degrees relative to the base ignition map. Positive extends the end-gas exposure. Default 0°. |
| `pad_wear_factor[4]` | Installed lining wear coefficient relative to the standard lining, FL/FR/RL/RR. Default 1. |
| `disc_specific_heat[4]` | J/(kg K), same corner order. New assemblies use catalogue iron 460 or carbon ceramic 1,100. Zero preserves the 470 used with older packed masses. |
| `disc_density[4]` | kg/m³, same corner order. Default 7,200 for grey iron. Catalogue carbon ceramic uses 2,350. |

`state.engine_torque` is net N m at the crank before the clutch, including pumping and mechanical friction. It can be negative during overrun. The garage comparison, standing-start protocol, lap results, consumables and exact workshop orders are in [PERFORMANCE.md](PERFORMANCE.md).

## The driver as a person

A car never spun as long as the built-in driver knew body slip and yaw rate without delay. The engine did not need a change for that: with the hands held still, full throttle without traction control at 40 and 110 m radius turns the car round, and so does the brake in a bend of 110 or 300 m with the balance bar six turns to the rear and no ABS (`test_spins.py`). As delivered the brake does not: see [Brake in a bend](#brake-in-a-bend). What changed is the driver ([driver.py](../driver.py), `HUMAN`, `ALERT`, `FOOT`).

| Quantity | Value | Basis |
|---|---|---|
| Slide felt after, dry road | 0.16 s, up to 0.03 s more with little talent and 0.06 s with full stress | Choice within the 0.15 to 0.25 s usually given for simple reactions |
| Slide felt after, wet road | 0.12 s, up to 0.01 and 0.02 s more | **A choice for playability, not a measured human value** |
| Speed that a driver overlooks for a bend, dry and wet | at most 8 % and 3 % (`DARE`), typical error 3.5 % in Push and 2.2 % in Balanced (`ERROR`) | Choice, see below |
| Slide that the driver started in Drift mode | 0.07 s | Choice: the driver waits for it |
| Steering wheel | at most 700 deg/s, 1,400 deg/s where it spins by itself in a drift | Estimate |
| Pedals, full strokes per second | throttle 5 down, 9 up; brake 9 down, 12 up | Estimate |

The reason for the shorter time in the wet is that an expected event is answered sooner than a surprise, and on a wet road a driver waits for the slide. The number was chosen by its result: with 0.16 s and more, rivals spun 0.4 to 0.9 times per lap in the rain in every variant that was tried. Gentler lane moves, softer steering and less countersteer did not cure it.

On a wet road the driver also uses only part of the dry effort: 72 %, or 76 % when the strategist orders Push. Four values were compared in the rain, each over 32 races of one lap with 192 cars. At 84, 80, 76 and 72 % the field lost 29, 22, 36 and 19 cars, with 48, 49, 53 and 38 spins. The losses do not fall steadily, so chance is a large part of them, and 72 % is only the best of the four.

After that a fault in the wet lane moves was found: a move was ended as gently as it was started, so the car ran up to 1.5 m past its aim, onto the grass at Hocheichen. Now ending a move comes first (`WETSTOP`). With this, the same 32 races lost 16 of 192 cars, 8.3 % per lap, with 36 spins in 183 car laps. All 32 player cars finished without a spin. Many of the other spins still start at Schwedenkreuz, where the car floats over 2 mm of water at 160 km/h and then grips again. Slower speeds in water, less throttle in a slide and a gentler way back to the line did not help there.

Between the late senses the driver works out where the car should be by now. On a dry road this starts from the slide felt last and follows what the hands have done since, for two axles with the grip and the slip at the limit that this very car has shown in its test laps (`foresee`). The driver counts on 35 % of the result (`KNOW`). An earlier version used the standard car's answer for every car. Cars with more grip or less wing do not answer like that near the limit, and the driver lost 8 of 27 of them, with warm tyres. Without the delay none of 20 was lost, and without the prediction 1 of 27. On a wet road the older, simpler idea of the car stays, because the test laps show the slip at the limit only in the dry: over the first 3.8 km in the rain it had 5 spins in 144 cars, the new one 19.

A car whose tail comes round in all but the gentlest braking trial is driven with 5 % of its cornering grip in hand (`NERVOUS`). One that only runs wide there brakes less into its bends and keeps no reserve: the front gives time. Until the car became narrow both cases took the reserve, which cost the track and the qualifying build 6 to 7 s a lap for running 15 to 18 cm wide. Running wide now counts from 40 cm (`WIDE`), because the planned line leaves 60 cm between the side of the car and the grass. With 15 cm the track build was 5 s a lap slower, and over twelve builds with three driver forms no fewer cars were lost. The road ahead is seen in advance, without delay. Without traction control the right foot feeds in the power and comes back when the rear wheels spin.

The step responses of the engine, for comparison with a real car: yaw inertia about 2,150 kg m² at 1,540 kg, 90 % of the yaw rate 0.15 s after a steering step at 100 km/h and 0.11 s at 160 km/h, yaw rate up by 19 to 24 % one second after lifting at 95 % of the limit. They look plausible for a mid-engined car. No instrumented data of such a car was available to check them.

**Lost downforce.** Nobody tells the driver that a panel has gone. In dry bends above 137 km/h, off the brake and out of another car's air, the driver compares the slip of the front and of the rear tyres with what they needed for the same force since the start (`compare`). If the front holds less than 95.5 % or the rear less than 97.5 % of the usual (`NOTICE`), the driver takes care at once and after another 12 s of such bends plans with less grip at speed; slow bends keep theirs. If the car then holds better than feared, some of it comes back. A pit stop starts new test laps.

| Lost at the end of lap 1, Push, four driver forms | Grip really left at 100, 180, 250 km/h | Noticed | Laps 1, 2, 3 in s |
|---|---|---|---|
| Nothing | 100 % | never | 484.8, 484.9, 485.9 |
| Floor | 102, 101, 99 %, but at the front: the tail is loose | in 4 of 4, after 0.2 to 0.5 laps, then in one or two more steps | 484.9, 487.2, 490.5 |
| Splitter | 97, 92, 89 % | in 1 of 4 | 485.9, then 484 to 494; one car left the road twice and lost 210 s |
| Diffuser | 101, 103, 103 % | never | 484.8, 484.5, 485.7 |
| Wing | 103, 104, 104 % | a small doubt in 2 of 4, 2 % | 484.7, 484.7, 486.1 |
| Bonnet | 101, 96, 89 % | never, it is the drag that costs | 484.7, 491.6, 492.7 |

The car as delivered runs wide at speed (20 % of the downforce in front), as road cars do. Without its wing or diffuser the front carries more of the rest, so it holds more in a steady bend and needs a quicker hand. For a computed ideal lap that is worth 3 to 5 s, for the driver with human reactions nothing. Owners who want it can turn the wing down or fit the long splitter.

In 36 cars over three dry laps in traffic, in Push and Balanced, nobody planned with less grip for a loss that was not there. The lowest reading was 97.4 % in front and at the rear. In the rain the driver does not judge.

**Slides against finishing.** Standard car, dry, 32 races of one lap: the player had 0.63 slides over 8 degrees per lap in Push and none in Balanced, no spin, and finished every time. All cars together had 2 spins in 189 car laps, and 4 of 192 were lost. More spins are easy to get and cost cars, because the rails stand about 3 m from the tarmac:

| Lone cars in Push, one lap | `DARE` 0.08, `ERROR['Push']` 0.035 | 0.10, 0.05 | 0.12, 0.065 |
|---|---:|---:|---:|
| Standard car: slides over 8 degrees per lap | 1.06 | 2.08 | 6.00 |
| Standard car: lost | 0 of 16 | 3 of 16 | 4 of 16 |
| Track and qualifying orders: lost | 1 of 16 | 1 of 16 | 8 of 16 |

Even the last pair gave only 4 spins in these 32 runs: most lost cars hit a rail before they went round. The first pair is in the game. Finishing came first in this choice. Whoever wants more spins can raise the two numbers in driver.py.

**Aids.** One lap alone in Push, standard car, eight driver forms: without traction control 8 of 8 finish, with tyres at 20 °C at the start 8 of 8, 20 s slower. With ABS switched off as well none finishes. All eight were lost between 2.4 and 3.9 km. The driver does not know how to brake without ABS, so leave it on.

**A crash in a live race.** Two track builds in Push: one ran wide at Metzgesfeld at 188 km/h on the first lap, slid 20 degrees on its way back over the grass and hit the rail at 110 km/h, with another car 26 m behind. The other one won in 943.1 s, with laps of 475.6 and 467.6 s.

**Time step at the rail.** A drive takes steps of 500 µs, metal contact 125. For a while a wheel near the rail asked for up to 31 µs, so that its rim moved about a millimetre per step. That made a pile-up cost up to 47 G instructions per 2 s, against 0.9 for six cars that drive, and stopped the race for everybody. 48 crashes of the standard car (60 to 250 km/h, 3 to 35 degrees, with and without throttle) were repeated with 16, 31, 62 and 125 µs: speed 1.2 s later within .7 %, crush, heat, depth and damage within 1 %, and no part more or less that came off. A start 1 cm/s faster changes them as much. So the finer steps are gone. `test_engine.py heap` lets six cars crash into the rail and each other; its worst half second took 5 times its own time before and .8 now, on one core.

What else a contact cost: the air was worked out at every fine step, now at most every 0.5 ms; the ground under each corner of the body and the folds of all 96 sectors of a rim are only worked out where they can touch. A wheel counts as near the rail by the speed at which it comes closer, not by its speed along the rail.

**Whose steps are fine.** The finer grid used to hold for every car in the world: two cars at the rail made all seven take 31 µs steps, 60 to 100 ms for a tick of 25 ms, and a shared race lost about two seconds. Now a car asks for itself (`Car::impact_window`). `World::step` puts it in one party with the cars that it, or a part that has come off either of them, could touch within a step (`World::near`), and each party takes its own steps; all others go on at 0.5 ms, as they would with nobody in trouble. A car out of reach of a crash therefore drives on as if there were none, and the crash runs as if the car were alone, both to the last bit (`crash_alone` in check_drive.hpp). The wakes are read once per 0.5 ms step. A recorded race with two crashes takes a third of the engine time (6.2 against 20.5 ms per tick on average), and the room loses 0.2 to 0.4 s instead of 2.0 to 2.2 s. Quiet driving is unchanged to the bit and in cost. A race in which a wheel comes close to a rail at speed is not the same to the bit as before, because the cars that are not near it no longer change their steps.

## Sliding contact between cars

Two sliding flanks previously kept their first material contact point as the bodies passed. A skew tyre pair could also convert spin into a false normal closing velocity. The shoulder now loads the opposite shoulder or door, and an overlapping rim barrel can carry a separate metal load. The pressure centre follows the current overlap. Reproductions, material assumptions, force measurements and the garage handover are in [RUBBING.md](RUBBING.md).

## Inside the engine

`internals.py` measures the engine as it is built and `engine/internals.cpp` works out one cylinder from that: its cycle at the 16 speeds of the torque curve, the speed at which each valve leaves its cam and the one at which it meets the piston, the landing speed on the seat and the temperature of the valve heads. The torque curve is the design curve times the work of these cylinders over the work of the standard one, so the delivered engine keeps its curve exactly. A new cylinder costs about 2 ms, equal ones are looked up. While driving, the engine only compares the crank speed with `valve_hit_rpm` and adds up `valve_burn`.

### Valve gear

- Float: the lobe asks the spring for m h″ω². With 107 g, 260 N on the seat and 32 kN/m the intake valves follow the cam to 9,130 rpm and the exhaust valves to 9,440 rpm. Past that they open longer and the engine breathes worse; the exhaust valves meet the pistons at 10,780 rpm. The rev limiter cannot prevent that on a missed downshift. This replaces the former `limit` of a set of springs.
- Lash: cold .20 mm intake and .30 mm exhaust. An exhaust stem at a mean 230 °C in a head at 100 °C takes up .18 mm. Without lash the valve stays open when hot. It then keeps only the heat path through its stem, reaches 1,250 K instead of 1,000 K and burns through in about an hour at full power. Too much lash lands beyond the clearance ramp at over 2 m/s instead of .35 m/s and wears the seat with the square of that.
- Cam timing and duration change the filling through the cycle. Long cams give 2 % more torque at 9,000 rpm and 6 % less at 1,000 rpm. There are no pipe waves in this model, so the gain is smaller than on a tuned atmospheric engine.
- A valve that lacks a keeper, retainer or spring drops on the piston at the first turn.

Sources: Heywood ch. 6, 12 and 14 for flow areas, valve cooling and slider crank; Shigley ch. 10 for the spring rate; Norton for the cam. Valve, spring and tappet masses are typical of 33 and 28 mm valves in bucket tappet engines. These are estimates: the mean temperatures of stem and head, tip-height spread ±.06 mm, spring spread 3 to 4 %, sprocket spread ±3 crank degrees, seat life of 300 hours, and oil loss of .06 l an hour through an open guide.

### Pistons, rings and rods

- Ring gap: .47 mm on top and .58 mm below, cold. In the delivered alloy block .24 and .48 mm are left at full power. A new ring comes .15 mm tight and is filed open against a feeler gauge; filing cannot be undone. Not filed it still works at standard boost, but in the iron block, which grows less, or with more boost its ends meet and it scores the bore.
- Leakage: the two gaps are orifices in series, .25 mm² in all when sound. That is 2.7 % of the charge at 1,000 rpm and .3 % at 9,800, so worn rings cost most at low revs. A leak-down tester reads 5 % on the delivered engine. Missing rings lose over 40 % of the work at 1,000 rpm.
- Rod bolts: two M8 at 45 N m clamp 57.5 kN. The cap lifts when four fifths of the pull of piston and rod reach that, at 12,100 rpm, and the bolts yield at 12,800. Titanium rods and tapered pins move this past 13,300. A lifted cap hammers its bolts apart in 20 s, and the rod then stops the engine. This replaces the `limit` data of the rods.
- A new piston or rod is up to 6 or 8 g over its drawing mass and is ground down on a scale. The oil ring keeps oil out of the chamber: without it the level falls. A wrist pin without its clip walks into the bore.

Sources: ring gaps from the CP-Carrillo ring sheet (.0055 of the bore for boost; the second .1 to .2 mm more) and bracketed by the DSS sheet; leak-down orifice from FAA AC 43.13-1B; 1 to 10 % is the usual reading of a sound racing engine. Estimates: ring and bore temperatures, .5 mm land clearance, side leakage .16 mm², scuffing coefficient 1e-4, 40 hours for .1 mm of ring wear, 20 s for loose bolts, masses of pins, rings, pistons and rods.

### Crankshaft bearings and oil

- `engine_bearing` follows the journal of each main and rod bearing through 720 crank degrees under the gas and inertia forces of its rods. The delivered engine runs on .6 to 6 um of oil. Metal touches only below 3,000 rpm at full load and when the oil is hot: pulling hard from 1,000 rpm wears a rod bearing out in 5 hours.
- Clearance: .050 mm on the mains and .045 mm on the rods, .0009 and .0008 of the journal. A new crank, rod, block or shell is a few um off its drawing size. Shells come in grades of 3 um.
- `engine_oil` balances the pump against what leaves through the bearings (clearance cubed) and the holes to heads, turbochargers and piston jets. Oil for a rod has to enter the turning journal against rho (w R)^2/2, 3.2 bar at 9,000 rpm. One main cap left loose drops the pressure at idle from 2 bar to .2, and the rod bearings starve. This replaces `firm('mains')**2`, and `firm('oilpump')` now scales the pump.
- Without a pump, pickup or sump the engine still runs. All bearings are then dry: at 8,000 rpm the overlay lasts about 3 seconds, at 3,000 rpm a quarter of a minute. The bearing seizes and stops the engine.
- Oil grade: 10W-60 takes 1.6 N m at 540 N m and cuts bearing wear in hot oil by half or more; 5W-30 gives .4 N m and wears up to twice as fast.
- Engine friction is FRICTION_ plus the difference between the bearings of this build and the delivered ones. These take 9 of the 36 N m at 6,000 rpm.
- Thrust washers leave .15 mm of end float. With less than .03 mm the hot crank is clamped and drags 11 N m; above .20 mm it rubs the middle bearing.
- A missing crank seal loses half the oil. Without its oil jet a piston runs hotter, and its rings need more gap.
- Bolts from the side hold each main cap against the push of the 90 degree banks. Without them the caps slide 6 to 9 um: a small effect in the delivered engine. How long the bolts last is under *Bolts of the bearing caps*.
- Rebalancing the crank for lighter rods was tried as a setting and dropped: with 250 g too much on each throw the friction changed by .06 N m and no bearing wore. The masses still count in the bearing loads.

Sources: clearance .0007 to .001 of the diameter from MAHLE Aftermarket (Clevite); end play .004 to .008 in from EngineLabs' article on thrust bearings; oils from the data sheets of Mobil 1 0W-40 (77 and 13.5 mm²/s) and Castrol EDGE 10W-60 (160 and 22.7 mm²/s). 5W-30 with 61.7 and 11.0 mm²/s is typical of the grade (estimate). Estimates: shear thinning .85, roughness .45 um, wear coefficient 1e-7 with oil and 1e-6 without, overlay 15 um of 120 MPa, oil holes 4 mm², bolt stiffness 1e9 N/m, pressure trace of 95 bar at full load.

### Block, heads, gaskets and measuring

- Head bolts share one gasket and let each other go: a bolt that gains clamp takes 10 % of that from its neighbours, fading over .12 m. After one round the first bolt holds 87 %, after three all are right. The crew goes down in rounds of 40, 70 and 100 % from the middle outwards and repeats the last until nothing moves.
- Compression ratio follows from the volumes: 499.6 cm³ swept, 52 cm³ in the head, the gasket's fire ring and the crown. A new head has chambers up to .5 cm³ off, a new block a deck up to .04 mm off.
- A missing gasket or seal costs oil or water, boost behind the turbochargers, or exhaust gas in front of them. A core plug that is missing empties the cooling system, an oil gallery plug takes the oil pressure.
- The chain without its tensioner runs the cams 6 degrees late, without its guide 3.
- Head dowels have no number of their own. The gasket and head cannot go on without them.

Estimates: all shares in SEALS and at the manifold gaskets, slack of the chain, the settling of the gasket (range from Bickford, *Introduction to the Design and Behavior of Bolted Joints*: 10 to 40 % in a round), spreads of chamber and deck.

### Against a real engine

Quantities that follow from the layout (90 degree V8, 4 camshafts, 4 valves, 5 main bearings) are exact. The others are estimates for an engine of this kind.

| Family | Real V8 | In the game | Left out, and why |
|---|---|---|---|
| Pistons, rods, rod caps | 8 + 8 + 8 | 8 + 8 + 8 | |
| Wrist pins and clips | 8 + 16 | 8 + 16 | Pin bushes, 8: part of the rod |
| Piston rings | 24, the oil ring in 3 pieces: 40 pieces | 24 | Rails and expander of the oil ring are one part |
| Rod and main bearing shells | 16 + 10 | 16 + 10 | |
| Thrust washers | 2 to 4 (estimate) | 2 | |
| Crankshaft, main caps, crank seals | 1 + 5 + 2 | 1 + 5 + 2 | Caps are often one ladder frame |
| Valves, seats, springs, seals, retainers | 32 each | 32 each | |
| Keepers | 64 | 64 | |
| Spring washers, lash shims, bucket tappets | 32 each with shims, else hydraulic | 32 each | |
| Valve guides | 32 | 0 | Pressed in for life; the game has no wear of a guide |
| Camshafts, sprockets | 4 + 4 | 4 + 4 | Cam phasers and their valves: this engine has fixed, slotted sprockets |
| Cam bearing caps | 20 | 20 | |
| Timing chains, tensioners, guides | 1 to 4, 1 to 4, 2 to 8 (estimate) | 1 + 1 + 1 | One chain in the game |
| Oil jets | 8 | 8 | |
| Oil pump, pickup, filter, sump | 1 each, a dry sump has several pump stages | 1 each | Inside of the pump: one part |
| Core plugs, gallery plugs | 8 + 3 to 15 (estimate) | 8 + 3 | Only the plugs of the main gallery |
| Dowels | 4 for the heads, about 10 more (estimate) | 4 | Dowels of covers and gearbox place nothing that changes the car |
| Gaskets | about 20 to 30 (estimate) | 2 head, 2 cam cover, sump, timing cover, 2 intake, 2 exhaust, water pump, 2 drain washers: 13 | O-rings of sensors, plug tubes, injectors, throttle and turbo lines: each would only repeat the effect of its neighbour |
| Plugs, coils, injectors, rails | 8 + 8 + 8 + 2 | 8 + 8 + 8 + 2 | High-pressure pump and lines |
| Sensors, wiring, brackets, hoses | about 100 (estimate) | loom and computers of the car | No effect of their own in the simulation |
| Screws of the engine | 200 to 400 (estimate) | 241 | Clips, brackets and covers without an effect |

In all the engine group has 538 parts and 241 screws, 779 pieces. Turbochargers, manifolds and cooling are counted in their own groups. For comparison: Bentley gives more than 700 parts and 26 hours for its twin-turbo V8 (EngineLabs; the text does not say whether screws are counted). Bugatti names more than 1,800 bolted joints for the final assembly of a Chiron, 1,068 with a documented torque. An ordinary car is often said to have about 30,000 parts, a rough figure without a primary source.

Putting the engine together from new parts takes 538 parts, 241 screws with 2,177 turns (8,708 strokes of a quarter turn with a ratchet), 62 tightenings more for the rounds on the heads, and about 44 shims, shells and rings to choose or file. The whole car: 818 parts, 1,182 screws, 10,891 turns, 43,564 strokes. There are 142 different measurements to take. These are counts of what the simulation needs. Real assembly has more steps, cleaning and oiling among them.

## Screws that were not tightened

Every screw of the car, all 1,182, tight or not, lives in the engine now, and one law works on all of them (`physics/fastening.hpp`, `physics/holding.hpp`). It gets no names, no list of what may fall off and no times. Whether a screw loosens follows from its clamp, its thread, its length, the friction it has, the mass and place of its part and what the drive does there.

**Turning back.** Faces that slide under a screw drag its head and thread along. While they slide sideways their friction points against the slide, and what is left of it against turning is small. So the pitch turns the screw back a little with each swing. The rate follows from the geometry of the rings of friction, without a fitted number. A lock holds with its own moment until the end.

Against a measured curve: W. Eccles, *Tribological aspects of the self-loosening of threaded fasteners*, thesis, University of Central Lancashire 2010 (clok.uclan.ac.uk/6649), M8 zinc plated, 15 kN, 12.5 Hz, .65 mm each way. Figure 7.11 was read by eye off its grid, about .3 kN either way. The thesis does not give the clamped length; 30 mm was assumed. Nothing was fitted.

| Cycles | Law kN | Fig. 7.11 kN |
|---|---|---|
| 10 | 12.3 | 13 |
| 20 | 9.5 | 11.6 |
| 28 | 7.3 | 9.5 |
| 40 | 4.0 | 7 |
| 50 | 1.2 | 5.2 |
| 60 | 0 | 3.9 |
| 80 | 0 | 1.8 |

The law is too fast. It stays inside the scatter of the twelve plain nuts in his figure 5.3a, does not show the slow tail, and does not contain the settling at the start. With a nylon insert 1.4 kN stay, he measured .5 to 1.5 (fig. 5.5h). His spring washers did not help (fig. 5.3b), so here they do not either. Below full slip parts of head and thread already creep (after Pai and Hess, J. Sound Vib. 253, 585, 2002; only the abstract was at hand, so the onset at half of the friction is an estimate).

**Friction of each screw.** Its share of the torque belongs to the screw (`spread_of`): the wrench has its tolerance of 4 % (ISO 6789) and the friction in thread and head scatters. Both are drawn once when the screw is made. There are no dice while driving.

**A door** is a body on two hinge pins. What holds it is screwed on like everything else: the hinge leaves with two M8 each, the striker with two M8, the latch in the door with three M6, and the check strap with two M6 in the door and one M8 in the pillar. Strap (`door_strap`) and latch (`door_latch`) are parts of the list, so a mechanic can forget them. Seals press against the frame, and the wind works on both faces. Pins 10 mm thick and 30 mm long and the masses of the small parts are estimates in `parts/holding.py`.

The strap is weighed by its section, because no test load of a door check was to be found (FMVSS 206 only covers latch and hinges). All sizes are estimates:

| In the path of the strap's force | Yields at | Breaks at |
|---|---|---|
| Strip 16 x 2.5 mm of S355 with a 6.5 mm hole | 8.4 kN | 11.6 kN |
| Two M6 pulling through the door's 1.2 mm sheet, EN AW-6016 T6 (EN 1993-1-8, table 3.4) | 5.7 kN | 10.9 kN |
| Its three screws | By the law for every screw: clamp, shank, bending and fatigue | |

Fatigue of the strip: detail 90 of EN 1993-1-9, limit 45 MPa of amplitude.

One lap in Push, dry, for the left door (a careful car: 484.3 s):

| Screws | Lap s | What happens |
|---|---|---|
| All six bolts of hinges and striker at 60, 30, 10, 0 % | 484.3, 484.2, 484.5, 484.6 | Slips by hundredths of a millimetre, does not open |
| One hinge unbolted | 484.6 | Hangs on the other hinge and the latch, does not open |
| The six only started, 7 of 9 turns | 484.6 | Rattles, does not open |
| The six only started, 4 of 9 turns | 485.7 | Hangs open most of the lap, by up to 16 degrees |
| The six only started, 2 of 9 turns | 484.4 to 486.7 | One after the other tears out until 1.5 km. The door hangs on its strap. In one drive the bolt of the strap broke at 8.2 km and the door was on the road, in another it held all round the lap |
| All four hinge bolts missing | 485.0 | The latch holds the door until its bar breaks; then the door hangs on the strap, .46 m out of its place, until the bolt of the strap breaks at 8.3 km. In Balanced the same |
| Striker missing, or striker and strap | 484.3, 484.3 | The door opens 40 times, in right-hand bends, up to 68 degrees against the strap, up to 73 without it. On the straights the wind shuts it: its hinges are in front |
| Latch not screwed to the door | 484.6 | It lies loose in the door and still grips the striker: the door stays shut and rattles by 2 mm |
| Strap missing | 484.0 | Nothing to see as long as the door is shut |
| No bolt in hinges and striker | 486.1 to 486.8 | Hangs in the strap all round the lap, turned by up to 34 degrees and .6 m out, and beats a corner of the front clamshell loose |
| Nothing that is screwed to the car: no hinge, striker or strap | 483.4 | The door falls out in the first bend, after .1 s |
| Nothing screwed at all | 483.6 | The door falls out in the first bend, after .3 s |

**Is a forgotten door lost?** Without its strap, at once. With it, it depends on the strap, whose hardest pulls were 4.6 kN without the striker and 6.0 to 6.6 kN with the door hanging in it. That is just above where the sheet of the door yields. What breaks in the end is not the strip but the M8 in the pillar, bent by the pull 24 mm in front of its face. An open door is no sail that tears off, because the wind turns it towards shut.

**Loads pass on.** What a loose part, a blow or a contact does to a tight part goes through its screws to its host in the same step, and on from there until a loose part or a body of the car has it (`Holding::press`, `bear`). So the bolt of the strap feels the swinging door, and each blow counts for its fatigue and turns it back if its faces slide. A ring on a part that is itself screwed to another holds that one (`bearer`): the latch holds the door as long as the latch is screwed on.

**Parts without screws of their own** are held by the screws of others (`Holding::find_pinches`). The engine gets what sits on what (`hold_stack.def`, from `needs` of the catalogue) and finds the clamps itself. Going up from such a part, the nearest part counts that is screwed to something farther down: its screws press the whole stack together. An anti-roll bar has the two clamps on the subframe, the crankshaft its five caps, a gasket its cover, a tappet the caps of the camshaft above it. Where nothing presses from above, a part may be closed round what both sit on, as the cap closes the rod round the crankshaft. As long as one of these screws clamps, the part goes with it, and its weight is shared by the screws, half through each of the two faces. With none left it is loose.

What stays without a clamp is told by its fit (`FITS`): pressed in, wedged, clipped or on a thread. Parts of the valve gear hang on their keepers, a perch on its own thread, and the shafts of the gearbox run in bearings that are not in the list. Only the liquids and the filter in the fuel hose have neither clamp nor fit and stay where they are.

One lap in Push, dry (a careful car 484.3 s), with all screws of these parts forgotten:

| Forgotten | What happens |
|---|---|
| Both clamps of the front bar | 486.6 s. The clamps fall off after .1 and .4 km. The bar no longer works, sinks by 7 mm and hangs on its two drop links |
| One clamp of the front bar | 486.4 s. The clamp falls off, the other one holds the bar, which no longer works |
| The lock ring of a perch | 484.3 s. Perch and spring stay: only the ring keeps the thread from turning |
| All five main caps | The crankshaft drops out of its bearings with rods and pistons. Engine failure after 6.3 s |
| One rod cap | Engine failure at once |
| The bolts of one head | Head, gasket and valves are loose. Engine failure after 10 s |
| The caps of one camshaft | Camshaft, shims and tappets are loose. Engine failure at once |
| Side cover and rear cover of the gearbox | The differential is loose with its gears. The car does not get past 2.1 km |

What happens inside the running engine is still the simple law of before (`cam_share`, bearing clearance): the loose crankshaft does not yet strike the block in the crank's own equations.

**Left behind.** A part on the road lies on the ground of its own place. Before, it was given the ground of the car that had lost it, and a door climbed 3 m into the air when the car had driven uphill. Every corner of it stands on the ground below itself: with one corner a step the door hopped by 3 cm and walked downhill at 7 cm/s, now it lies still 4 s after the fall.

**What else held parts without a screw.** Cables of battery, starter and alternator now hang on their terminal nuts, and let go when there is no nut. Radiators and intercoolers hang on the clamps of their hoses, and oil and brake pipes on their unions and, for the brakes, six clips with a screw each. Plugs, spring clips of small hoses and quick couplers are still ropes with an estimated strength (`CORD`), which nobody can forget.

The moment is not the same in every drive: a rounding in the last digit is enough for a bolt to survive one Karussell or not.

**Lean.** A part that leans further than its pressed faces give stands on their edge and levers the screw out (`Screw::edge`). Without that the screen in the dashboard, 6.2 kg on two M5 in one line, turned by 20 degrees in the Karussell at full clamp. With it the screen moves by .03 mm.

**Back to rest.** A part that all its screws and pins hold on one body is tight again where it lies after one swing on them, some milliseconds, in which no face slid. In the Karussell up to 19 parts of a careful car slip by a fraction of a millimetre at once, doors and brake pads above all; two seconds later none is left in motion. The state that a slipping joint leaves behind (`ease`) ends with that: a value left over from the jolt made the same joints look a thousand times too soft and unscrewed them within a second.

**Flanges that carry the drive.** A clamped flange whose friction is spent goes to the stop of its holes, and to the other one when the load turns round (`Joint::shuffle`). The rim turns under a load that stands still, so it creeps round its clearance once a turn. With the nuts of one wheel at 10 % it creeps .9 m in a lap, but by .06 mm at a time, and the studs follow that by bending: nothing turns (critical slip, Junker 1969). At 5 % the head slides too, the nuts run off within 700 m and the wheel leaves the car at 1.2 km. The tilt of a rim whose faces open in a bend adds no slip yet, so 10 % holds longer here than it should.

**What it costs.** Six cars for 60 s, measured in turn on one core of a machine full of other work: 4.7 to 5.2 processor seconds, against 4.3 to 4.5 with the fastenings as they were in the branch with the air alone. The limit of the test is 4 s. A screw that uses less than a tenth of what lets it creep, and of its endurance, is worked out only every eighth look (3.2 s) over all of that time (`Holding::rest`): were the whole shake of that time packed into one look of .4 s it would be √8 times as strong and still short of the half where creeping starts. On a careful car that leaves some 70 of 1,182 screws for every look, and the solver takes .40 s instead of .62. A car with a door in motion costs two to three times as much as a careful one.

**What it costs now.** A sampling profiler counts the time inside the solver of parts and screws: .43 s for six cars and 60 s, .61 s before (three runs each, all within .03 s). Saved: the parts that are out of place are listed when something comes loose and not looked for with every picture, a joint knows its rows of screws, signals that push on nothing are not summed, and a bolt group in play that rests on friction is left alone.

**What a pile-up costs.** In `test_seven_departures_one_finish_and_rematch` thirteen cars run into the queue in the pit lane and four come apart into 15 to 57 moving parts. Sampled with a saved world (`wear/pile.py`): 76 of 82 loose parts lay still with firm screws and waited out a fixed half second; every plan threw all contact pairs away and searched them again; every plan solved all 700 tight parts though a few had changed. Now a part rests after one swing without a slide, pairs stay while both bodies stay the same, and a tight part is solved again only if what is asked of it or what holds it has changed (`Holding::solved`; the same bits as without). A tick of 25 ms in the settled pile-up takes 7 to 20 ms instead of 50 to 60, the three ticks of the blow about 90 to 150 instead of 100 to 226. There is no limit on the number of parts. The larger part of the test's time was `Assembly.damage`, which solved the whole engine to read one number that no gas law enters: `Assembly.engine_health` gives it alone. The departures take 2.3 s instead of 4 to 4.8, on a full machine; the test allows 4.

**A contact does not depend on who sleeps.** Only corners of loose parts were tested against the shapes of others. When a small part came to rest, its corners vanished and a loose panel went through it. In 24 drives with a door without screws this tore the strap in 8, by chance. Now both sides count. That showed two faults of the data: the side radiator and the beam in the door stand in the same place in the catalogue (35 x 40 x 120 mm), and the arm of the check strap stood inside the door, which has no hole for it in our shapes. The first pair does not touch, and the boxes of a door now leave the opening through which the arm stands (`opened` in parts/holding.py, 1 % of the door).

**Parts touch the metal as it is drawn.** The boxes of a part stand out from its sheet: of 622 boxes, 475 by more than 1 mm where a neighbour is, 50 mm in the middle. A wing without bolts leaned on air there and flew or stayed by chance. Every part that has a mesh in car.glb now meets the others with its triangles (`physics/surface.hpp`): the normal, the friction and the edge are those of the real faces. A point has touched when its way crosses a face, so a thin sheet cannot push it out on the wrong side. Points stand on the open edges every 3 cm and on corners; boxes that meet drawn metal have points along their edges too. Boxes remain for the ground, for hollows and for the ways of `part_way`. A corner drawn up to 1 cm through a sheet stays on the side of its own shape. Where the drawing would hook a part on its way off (the way it is taken off, or a turn on its hinge pin, 50 cm looked at) that point does not count: a car can be taken apart. A seam inside one part is no corner either: the cam cap used to push the shaft along at the joint of two of its cylinders.

**A wing without bolts.** It falls over backwards by 60 degrees under its own weight and lies on the body, also in still air. In the tunnel, with the wind rising to 150 to 350 km/h, it goes at:

| Yaw, degrees | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Goes at, km/h | 130 | 128 | 127 | 125 | 124 | 122 | 121 | 120 | 118 | 115 | 115 |

The wind that is asked for changes this by 2 km/h at most. At 100 km/h it stays, and so it does at 135 when the wind rises slowly: the rise itself is a gust. On the road (rolling start at 94 km/h) it is off after 130 m, in the first bend, with either driver. With the bolts in by .15 of a turn it stays in the tunnel: it lifts 15 to 16 mm (up to 26), the downforce then holds it on its posts and the body. Nothing shakes there. On the road these bolts are out after 10 to 50 m and it goes in the same bend.

**A cylinder head without bolts.** Nothing pushed on the head before. `physics/lid.hpp` now follows each shot: pressure over the crank angle, what leaks through the gap, the force on the lid. The gap is the way of the head in the solver, without a limit. The other side of that force needs no line of its own: the solver gives a base the change of momentum of its loose parts. Adding it twice pushed the car sideways with 5 m/s2, so `test_head_without_bolts` asks for a straight line. All bolts of the left head left out, rolling start at 94 km/h: the head lifts .4 mm with the first shots and .6 mm in the first two seconds, where the intake manifold, which is bolted to both heads, still holds it by friction and by its bolts. The torque falls from 520 to 560 N m to 240 to 300. The good bank alone gives 200, so at 7,000 rpm the lifted one still keeps a part of its work; at 250 rpm a gap of .1 mm leaves none. The coolant is gone after 8.2 s, 2.8 l of oil after 10 s. The bearings run dry and the engine stops after 20.6 s. Before it ran 88 s, because no gas pushed on the head and the leak had the size of a crack. Estimates: twelve passages of 10 mm for the coolant, one of 6 mm for the oil. Left out: the timing chain that a lifting head pulls on, coolant in the cylinders, which end of the head lifts first.

**Contact.** Parts have simple convex shapes: box, tube or disc of the catalogue, else boxes derived from the car model by `parts/collision.py`. Corners bear 1 MN/m, flow at 6 kN and give their energy off within 3 ms (estimates). A corner that has flowed keeps its dent. Shapes that already overlap by more than 1 cm as built do not touch each other. Friction on the ground is .5.

**What a loose part does to the car.** The body that it hangs on is part of the same equations. Heard one step late, 8 of 10 kg on slack screws make 1.48 times the energy of a blow; solved together at most .40 times come back (`test_holding swinging`).

**Parts of the engine weigh more than the engine.** The rows of parts on the engine add up to 422 kg and 55, 67 and 24 kg m2, the engine body of the car has 310 kg and 18, 20 and 13 kg m2 from a rule of thumb (`car.cpp`). When many of its parts shook loose in a crash, more came off than there was. The law now leaves such a body half of itself. The masses have to come from one table.

**Joints that only have play.** A nut that stays on its thread leaves the play of the hole, .4 mm at most:

| Joint, all its screws at 0 % | What it does |
|---|---|
| Flange of a turbocharger | 10 g/s of exhaust gas and 13 kW escape at full load. The wastegate gives it back, boost stays at .8 bar. With the flange off: 166 g/s, .4 bar, 369 instead of 433 N m |
| Damper eyes | The spring keeps the eye on one side. It floats only when a wheel hangs in the air. Then the pins meet again with a blow |
| Links of the anti-roll bars | Bar force only past the play. In a steady bend at 160 km/h over a wavy road the car leans 1.80 instead of 1.74 degrees |
| Disc on its bell | The disc turns ahead of its bolts and slaps when the brake comes on: the jump in wheel speed grows from .23 to .40 rad/s |

**Seals.** A seal leaks when what is left of the clamp is less than factor x pressure x contact area. Factors: rubber 1, flat copper 4.75 (gasket factors m of ASME BPVC VIII-1, appendix 2, from memory), metal cone 2 (estimate). The gap is the unevenness of the faces, .03 to .2 mm (estimates), the flow that of an orifice with coefficient .62. The oil filter needs 2.5 kN at 5.5 bar: at 5 % of its torque it has 1.6 kN and pours out 8 l in about 20 s, at 10 % it has 3.2 kN and stays dry. What follows from the loss:

| Fluid | What happens |
|---|---|
| Oil | The gallery pressure falls when the hole takes more than the pump has to spare. Below 2 l the pump draws air. A rod gets oil only against rho (w r)^2 / 2 of the turning journal. The share that is missing wears the bearings at their dry rate, and a worn one seizes |
| Coolant | After a third is gone the pump draws air, after two thirds nothing moves (estimates). The heads (21 kJ/K, estimate) take up the heat |
| Brake fluid | What leaves during a stroke is missing at the end of 18 mm of piston travel (estimate) and the pressure of that axle falls. After 50 ml per corner air comes in |
| Gearbox oil | 2 l. With less than a quarter left the teeth scuff through in 8 minutes at full load (estimate), and nothing drives any more |
| Fuel | Runs out of the tank sooner. There is no fire |

**Covers in the wind.** Every tile of the skin belongs to a part (`parts/air.py`) and its pressure (`physics/LAWS-panel.md`) reaches the screws through that part. A part that moves on its own is in the wind at the place and angle where it is, step by step; a part that is gone leaves a hole. The air inside is one volume that fills and empties through the gaps and is pushed by panels that swing (`physics/volume.hpp`). Gusts of 10 % reach every tile, and a panel that stands in the stream sheds eddies of 30 % of its load at a Strouhal number of .2 (both shares are estimates).

**In the picture.** `car_moving` gives for each part out of its place the motion of space that brings it there. The state of every car has it as `moved`, and `RaceCar.stir` in `race/car.js` draws doors, lids, wings, glass, hinge leaves, strikers and straps with it, and the wheel on its hub. Parts of the brakes and of the closed engine bay are not drawn moving. A crumpled corner still opens bonnet and door by a rule in the page (`swing`), until the crash itself loads their latches.

**Links.** A rod with play knocks each time its load changes sign, and each knock slides its pins by the play. Without its lock nuts the tube turns with that, so camber and toe wander, and after its last thread the link falls out. The way it turns is an assumption: always out.

**Cams.** A cap that backs off lets the camshaft rise, and the valves of that bank open less. A sprocket that slips on its cam runs later and later by .02 of the slip (estimate), up to 10 degrees, and the valves meet the pistons as for any wrong timing.

### Every kind of screw at a tenth of its torque

These numbers come from the model before the engine held the screws, and have to be driven again. Two laps in Push on a dry track, all 1,161 screws that it had then, in 215 kinds, one kind at a time on all corners. A careful car takes 497 s a lap.

| What happens | Screws | Which |
|---|---|---|
| The car stops or crashes | 246 | Rod bolts .3 km, wheel nuts .4, hub bearings .8, hub nuts .9, vernier screws of the cams 1.6, cam caps 3.5, caliper halves 3.8, sprocket bolts 5.7, crank bolt 5.8, lock nuts of the tie rods 7.8, main caps 8.4, alternator 11.2, climate compressor 11.6 (both share the belt of the water pump), shift actuator 16.5, head bolts 17.1, engine mounts 17 to 30, rack 18.1, link bolts and pick-ups 18 to 42, bell housing 22.9, clutch cover 30.4 |
| A part or its screws are lost, the lap goes on | 131 | Clamshells, floor, diffuser, dive planes, skirts, gurney flap, roof, side and rear windows, down pipes, silencer, side bolts of the main caps, loom clips (22 s a lap), mats, insulation |
| Slower | 61 | Front toe pick-ups 183 to 241 s a lap, lower outer link bolts 6 to 20, lower lock nuts up to 14, banjo bolts 8, wastegate 2 to 6, gear hub screws 3, pad pins 2.5, intercooler 1 to 2 |
| Clamp all gone, still in place after 42 km | 128 | Flywheel, crown wheel, dampers, upper outer link bolts and lock nuts, anti-roll bars, disc bobbins, driver's seat, pedal box, mirrors, shift drum. They would go later: the flywheel after 11 minutes at full load |
| Nothing | 595 | See below |

Why nothing happens to the rest: a screw at a tenth of its torque still presses with a tenth of its clamp, some 700 N for an M6 and 2,300 N for an M10. The share of the clamp below which each starts to slide or leak at full load, whichever comes first:

| Share | Kinds |
|---|---|
| Up to 1 % | Drain plugs of sump and gearbox, coolant pipe clips, radiator hoses, header tank, battery terminals, balance bar, fuel pump and unions, oil cooler lines, valve stem nuts, steering wheel nut, crash structures |
| 1 to 3 % | Hose clamps at the pump and thermostat, oil lines of the turbos, bleed screws, column bracket, wheel sensors, radiators, fan, covers of cams, chain and gearbox, exhaust hanger |
| 3 to 6 % | Unions of the brake hoses and lines, steering joint and pinion clamp, thermostat, water pump, plenum, intake manifold, sump, coils |
| 6 to 10 % | Oil filter, fuel cell, side cover of the differential, manifold nuts, turbo hoses, chain guide and tensioner, belt tensioner, spark plugs, injectors, battery strap, windscreen |

Joints of the engine that hold at a tenth: caliper bolts, wing and wing posts, drive shafts, subframes, splitter, doors, rear anti-roll bar. Their load stays under friction, or they slide so little that more than half of the clamp is left after two laps.

`car_adjust` hands the changed car to the engine while it drives: engine map, clutch, cooling, brakes, seals, rod lengths and air forces. Position, speed, temperatures and wear stay as they are. Masses change at the next stop.

## Wear and maintenance

110 of the 212 kinds of parts wear (602 of 818 parts), and so do coolant and brake fluid. The other 216 parts do not within the life of this car, with the reasons in `LASTS` in wear.py: they carry far less than their fatigue limit, nothing rubs on them, or they fail by chance, which this game does not have.

**All lives are estimates.** They were set in hours of the reference lap (150 km each). Published figures to hold them against, at the real pace (`SLIPSTREAM_AGEING=1`):

| | Published | Here |
|---|---|---|
| Engine | 100 h inspection, Porsche 911 GT3 Cup (992), PCCF technical note 06/2024; 10,000 km rebuild, Lexus RC F GT3 (toyota.com/racing); 20,000 km rebuild, Audi R8 LMS (audi-mediacenter.com) | bearing shells, rings, pistons due at 9,000 km or 60 h |
| Gearbox oil | 60 h, later shortened, same Cup car, PCCF note 08/2024 | 3,500 km or 23 h |
| Wet brake fluid | at least 155 C, DOT 4, FMVSS 116; typical 162 C, Motul data sheet, about a year old | 195 C for a racing fluid (from memory) |

No source was found for clutch, wheel bearings, joints, drive shafts or hoses.

**Laws.** Oil, rubber and hoses age with heat by Arrhenius. Bearings, gears, springs, rods and hubs count load cycles with a power of the load (Miner): 6.6 on torque for gear teeth, which is 13.2 on contact stress in ISO 6336. Rings, turbo shafts, joints, dampers and dogs wear with the work of friction (Archard). Filters clog as a cake that adds resistance. Discs crack with the number and size of their heat swings. Brake fluid takes up water with time. Used oil and a full filter make the inside of the engine wear up to 5.5 times as fast.

**Bolts and gaskets.** The head and rod bolts of this car are tightened to 70 % of yield. They stay elastic and may be used again; overtightening and fatigue were already counted. A gasket that has run hot loses part of its life when it is refitted by hand (`REUSE`). The crew always takes a new one.

**A worn joint is not a loose screw.** A ball joint with play knocks inside itself. These knocks used to count as slip between the clamped faces and unscrewed the tight bolt: 3 micrometres of play in a tie rod grew to 246 in 100 s and put the car off the road. Only the play that the screws leave counts now.

**A wheel with a little play.** With 3 micrometres of play in every hub the car broke in the Karussell. Three faults of the engine caused it, all in the hub that comes into force once wheel or hub has play:

- It was too soft and leaned about 1 degree under a side force of 5 kN. Now it gives 11 kN m per degree (estimate).
- The torque of the caliper ran through the hub, 34 kN instead of 4 kN. The caliper sits on the upright, so the upright takes it now.
- The worst point of the joint, times three, was held against the strength in shear. Now force and moment of the whole joint are summed and judged like those of a bolted seat.

A rim on loose nuts also walks round its clearance once each turn, which turns the nuts. This was missing. With play of 3, 50, 120 and 250 micrometres in all hubs, twelve laps in Push took 498.2 to 501.3 s and none ended early. So a worn wheel bearing now has real play in its hub, up to .12 mm at the end of its life, and none before half of it, while its preload wears off. Four bearings at 95 % of their life: 499.1 to 501.2 s. The pads are pushed back as before.

Wheel and hub screws, all four wheels, two laps in Push, km until the car stops:

| Share of torque | Wheel nuts | Bearing flange bolts | Hub nuts |
|---|---|---|---|
| 5 % | .6 | .7 | 2.0 |
| 10 % | .4 | .8 | .9 |
| 20 % | 1.1 | 6.2 | both laps |
| 40 % | 4.1 | both laps | both laps |

**1,000 km, shortened.** One lap in five was driven in the engine and its loads counted five times; Push, dry, pace 10.

| km | Never serviced: lap, power | Serviced every 103 km: lap, power before service |
|---|---|---|
| 103 | 497.0 s, 381 kW | 497.0 s, 381 kW |
| 206 | 502.3 s, 354 kW | 501.0 s, 356 kW |
| 310 | 509.1 s, 308 kW | 498.8 s, 372 kW |
| 413 | 520.1 s, then the crank bearings seize | 501.2 s, 344 kW |
| 516 to 1,032 | – | 499.9 to 503.8 s, 333 to 363 kW |

Tyres and pads of the first car were changed when they were 60 % worn. Due in this order: engine oil (100 km), oil filter (150), plugs and air filters (200), brake fluid (250), dampers (300), calipers and gearbox oil (350), clutch (400), wheel bearings, disc bells, fuel filter and differential plates (450), links, belt, brake hoses and gears (500), drive shafts (550), turbochargers (700), valve springs (800), rings, pistons and shells (900).

**First lap.** Push with all seven builds and Balanced with the standard car give the same states bit for bit as before.

**Hard rubber while driving.** Friction is proportional to `tyre_mu`, so the engine scales its table by one factor for each wheel. It hears of each tenth of the life of the rubber.

**What it costs.** Room with six new cars, 60 s, four runs each, branch and base in turn: 830 against 813 million instructions per simulated second. The clocks of three rooms (`test_rooms.py`, four runs each in turn on a busy computer): 1.90 to 2.08 before, 1.98 to 2.03 now. Differences seen earlier were the load of the computer. Used cars cost more. Each new spec used to take 331 million instructions, mostly for 13 oil films. Now it takes about 133 million: masses stay until the next stop, and the oil films are solved one bearing per tick. Parts that have only aged are told to the engine at most every 30 s. A car with worn bearings in all hubs costs 45 % more physics, as each wheel becomes a body of its own.

**Times of work.** Hands-on times are estimates. A clutch comes to 2.9 h for one person on this open racing car; an owners' forum gives 8 h of flat rate for a road-going 911 GT3, 3.4 h of book time for the water pump of a 996 (here 1.2 h, on a cold car) and 2 to 4 h to take an engine out. The 20 minutes for the oil to run out are the drip time an owner quotes from the maker for a 996 Turbo. Hot coolant waits 2 h (estimate); a radiator maker advises "a few hours" (natrad.com.au). Everything else in the table `TIME` and below it in workshop.py is estimated: lift 5 min, brakes 5 min a corner, wheel alignment 45 min, a tyre 10 min, charging 1 h. Oil and filter come to 41 min for a crew. In a pit stop everything is laid out, so its times stay as they were.

## Load and grip of a tyre

The anti-roll bars used to do next to nothing. On steady circles of 40, 100 and 300 m the difference between front and rear slip at 0.9 g stayed within 0.04 degrees while the front share of the load transfer went from 37 to 56 %, at 300 m even the wrong way. The cause was the tyre: its cornering stiffness was exactly proportional to load, so the outer tyre gained what the inner one lost. Only the fall of friction with load was left, and that was half of what is measured.

| | Before | Now | Basis |
|---|---|---|---|
| Cornering stiffness over load | constant | C₀N/(1+(N/N₁)²), N₁ = 39 kN per metre of width: 10.3 kN front, 11.9 kN rear | Pacejka's curve; a fitted 205/60 R 15 has N₁ = 1.35 times its rated load. Carried over to the two sizes of this car by rated load, not measured on them |
| Friction over load, power | −.09 | −.16 | .16 from the same fit, .18 from an example in Milliken |
| Reference load | 3.8 kN for each tyre | 3.8 kN on 265 mm of width, in proportion for others | Similarity: load counts against the rated load |

| Front minus rear slip at 0.92 g, degrees | Front share 37 % | 47 % | 55 % |
|---|---:|---:|---:|
| 40 m | 1.24 | 1.38 | 1.52 |
| 100 m | 1.33 | 1.44 | 1.56 |
| 300 m | 1.50 | 1.58 | 1.65 |
| 40 m, 1.02 g | 1.66 | 1.95 | 2.24 |

More share in front now means more understeer everywhere, and most near the limit. Of the real parts the blades do most: turning the front ones from 0 to 8 moves the share from 41 to 48 %, a soft or stiff bar moves it by about one point. The longitudinal stiffness stays proportional to load, as in Pacejka's fits. The grip learned on the pads rose from 10.31 to 10.82 m/s² at 120 km/h, because the inner tyres are far below their reference load, and from 10.62 to 10.74 at 250 km/h.

## Hands and feel

**Hands (`hands.cpp`).** `car_hands(car, {push, throttle, brake})` puts a person at the controls. `push` goes from -1 to 1 and is the share of what two arms can do. The arms have 20 N·m at the rim. Their force falls with the speed at which they shorten and rises to 1.3 times when the wheel pulls them (Hill's law, 20 rad/s without load), they damp the wheel with 1 N·m·s/rad, and muscles need 0.06 s. Steering wheel and arms have 0.10 kg m², the column 0.35 N·m of friction. A key or full stick is an all-or-nothing push that grows with 1.2 per second, faster while the arms are already working, and fades in 0.2 s. Against them stands the steering torque that the tyres and the pinion give, less the help of the steering motor (`steer_assist`), which ends where the motor's rack speed ends. A foot goes down in 1/6 to 1/7 s. All of these are estimates from the ranges in ergonomics tables, not measurements of one person. The law sees no road, no line and no slip angle.

A fourth value of 1 (`firm`) means hands that stay on the wheel, as every person has; the page always sends it. The bare push left the wheel to the tyres after a key: on a plain it was still turned 9 to 16 degrees 2 to 3 s after a tap at 29 km/h, and swung past the middle up to seven times at 198 km/h. A held key pushed on with 20 N·m, while the wheel is heaviest at 4 to 5 N·m at any speed, so it ran to the stop. Firm hands hold the wheel like a spring and damper towards an aim. The aim moves on while a key is down and slows as the share of the front footprints that would slide from the side slip alone comes near .55 (`Corner::skating`, from the brush law, so load, heat, water and wear are in it), with .3 s of foresight from how that share grew. Without a key the aim goes back to the middle. The aim moves no faster, on the way out or back, than the pull to the side may grow, 55 m/s3 with the pull per rad of the wheel taken as speed^2/(wheelbase times steering ratio): with one pace for all speeds a tap at 150 km/h came back so quickly that the wheel jerked between the key and the middle in long bends. On a plain a held key settles near 90, 55 and 40 degrees at 61, 119 and 198 km/h, and after a key the wheel is within 2 degrees of the middle in at most .5 s. At 150 m/s3 the shortest tap that a person can give, .075 s, already pulled at about 6 m/s2 at 160 km/h, too coarse for the fast bends; 40 to 70 drive alike.

A fourth value of 2 means that the first is the angle at which the wheel should stand, rad, as a phone held like a wheel gives it. The hands follow it within .15 s from 29 to 270 km/h and hold against the pull that they feel; without that the wheel stood a third short of the angle at 198 km/h. Nothing else is done for the person: they can turn it further than the tyres hold.

Measured with scripted people who press two keys, see .15 to .2 s late, expect the car to go on turning, and press when the pull to the side is 1.5 m/s2 off. Bare push: beside the road after 200 m at .55 of the pace of the built-in driver. Firm hands at 55 m/s3, one whole lap each, with .8 m more room to the edge than the racing line has: at .5 and .55 of the pace three of three finished, with one wheel beside the road once; at .62 one of two; at .7 none of one. So keys are for calm driving, and a fast lap needs a person who is better than these. Two rules were tried and left out because they changed nothing beyond chance: a faster way back to the middle (worse, five of five laps ended in a wreck), and full speed towards where the front tyres roll (120 slides on a plain, up to 47 degrees, are all caught without it as well). Stiffness, speeds, the share and the limit are estimates chosen on these runs.

**Feel (`feel.cpp`, `feel.def`).** `car_feel(car)` gives what a person in the car notices: torque and force at the wheel, how the rim and the seat shake (m/s² or N·m, and Hz), and for every joint with play the power of its blows in W and their rate in Hz. Parts that move on their own count their blows in the solver (`beaten`, `beats` of `car_held`). Sound, gamepad and picture only read these numbers. The page gets them as `car.feel`, and in the list `knocks` there every joint and part that strikes, `[left, up, ahead, W, Hz, kg]`.

**Levers.** `phys::worst_share` is the elastic method for eccentric bolt groups. Of six door bolts the two at the striker carry the door 0.8 m beside them, so they hold 1.5 % of what all six hold. The law takes the part as rigid and all screws of a group as equal.

## Wind tunnel

**Balance.** `tunnel.cpp` holds the car over a belt; struts fix its place and heading and leave heave, pitch and roll to the springs. A moving car in still air and a held car in moving air meet the same `Car::aero`. The engine turns nothing here, the belt drives the wheels.

**One law for every panel.** No coefficient belongs to a part any more. A panel has a place, an area, an angle and a thickness, and `physics/panel.hpp` gives its force, moment and the pressure behind it from the air that meets it. A panel that hangs open, is bent, turned or gone goes through the same function. [LAWS-panel.md](../physics/LAWS-panel.md) lists the laws, their sources and what is estimated.

| Standard car, 250 km/h on its springs | Drag N | Front N | Rear N |
|---|---:|---:|---:|
| As delivered (wing 4°, splitter 4 cm) | 2,367 | 2,520 | 5,410 |
| Wing 1° more | +14 | −35 | +148 |
| Splitter one hole further | | +55 | +1 |
| Long splitter | +1 | +290 | +12 |
| Rear perches 1 turn higher | −6 | +48 | −223 |
| Front perches 1 turn lower | −1 | +340 | +128 |

| km/h | 80 | 120 | 160 | 200 | 240 | 280 | 320 | 350 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Drag N | 238 | 537 | 957 | 1,500 | 2,175 | 2,957 | 3,808 | 4,555 |
| Front N | 203 | 461 | 840 | 1,357 | 2,106 | 3,560 | 4,862 | 5,262 |
| Rear N | 398 | 923 | 1,717 | 2,846 | 4,725 | 7,846 | 9,752 | 11,339 |
| Clearance front, rear mm | 57, 81 | 55, 77 | 52, 72 | 48, 65 | 41, 53 | 30, 33 | 18, 22 | 13, 17 |

The front no longer gets light at high speed. That came from the 19 facets, cut into whole tiles of 0.40 m, that carried the air before: a slightly different grid changed the front by up to ±700 N. Now 9,720 cells of the drawn skin do. Another grid of the same size changes the front by .7 %, twice as many cells by 2 %. [LAWS-panel.md](../physics/LAWS-panel.md) has the tables, `tools/check_air_grid.py` repeats them.

**With a panel gone**, same speed:

| Gone | Drag N | Front N | Rear N |
|---|---:|---:|---:|
| Nothing | 2,367 | 2,520 | 5,410 |
| Floor and skirts | 2,204 | 1,316 | 201 |
| Diffuser | 2,240 | 2,580 | 3,498 |
| Splitter | 2,334 | 1,494 | 5,993 |
| Wing | 2,148 | 3,157 | 2,987 |
| Bonnet | 2,530 | 2,100 | 5,481 |
| Left door and window | 2,473 | 2,557 | 5,495 |

**Not calibrated.** The laws are general ones with published constants, not fitted to this or any other complete car. The angle at which a diffuser stalls is set by one published body. On its springs the car sinks to 30 mm at 280 km/h, which about doubles the load of the floor against the blocks; stiffer springs would take much of that away. A 911 GT3 RS is stated with 860 kg at 285 km/h, this car has about 1,160 kg at 280.

**Against the track.** The clearance of each panel is measured at right angles to the surface under that panel (`bed`), with slope, crests and dips, camber, kerb and the 35 mm crown, without the fine roughness. The table is from the law before the present one, the front share of the downforce at 60 m/s from the engine and by hand from the measured gaps:

| | Level | 8% up | 8% down | Crest, 800 m | Dip, 800 m |
|---|---:|---:|---:|---:|---:|
| Before, all heights from one point of the road | .268 | .199 | .336 | .336 | .203 |
| Clearance per panel | .285 | .284 | .285 | .271 | .298 |
| By hand | .285 | .284 | .285 | .271 | .297 |

With the present law the share is .343 on the level, .333 up, .353 down, .344 on the crest and .341 in the dip, on the test car of `test_engine.py`. The rest of the difference is the pitch of the car on its springs. Held at the same heights, tunnel and track agree to .002% on the level, up and down. On its springs the driven car has 34 N more in front and 28 N more behind than in the tunnel, because its drive makes it squat.

## Brake in a bend

With the hands held still and a third of the brake in a bend of 300 m at the limit, the old car with tracks of 1.97 m went round in 12 of 24 trials, this one with 1.71 and 1.67 m in 1 of 24. Moving only the wheels of this car out to the old track brings the spins back. Nothing else does: not the bodywork, the anti-roll bars, the masses, the drive shafts or the outline. Without ABS neither car spins there.

The cause is the ABS. The narrower car moves 18% more load to the outer wheels, so its inner front wheel locks sooner and the ABS takes more pressure from it: 15.1 bar against 16.9, with 23.1 bar at the outer one. The outer front wheel then turns the car out of the bend more strongly. The brake balance rules the rest. Six turns of the bar to the rear without ABS spin the car in 24 of 24 trials at 110 and 300 m, six turns to the front in none.

**With the flow about the whole skin (branch `laws`)** the front takes more of the load when the nose dips: 33 % in a steady bend at 190 km/h, 42 % just after the foot comes down. In 40 cases (bends of 220 and 380 m, 88 to 99 % of the grip, 35 to 65 % of the brake, hands held still) the car then spun 22 times, against 5 with the air before. With the height of the gap held fixed in the calculation, a set of 20 other cases fell from 10 spins to 5, so it is the pitch.

| Standard car, 20 cases for choosing | Spins | Stop from 100 | from 200 km/h |
|---|---:|---:|---:|
| 45/60 ramps, 8 plates, bar in the middle | 10 | 32.0 m | 124.7 m |
| Bar 2 turns to the front | 4 | 33.2 m | 129.4 m |
| 45/30 ramps | 7 | | |
| 45/30 ramps, 12 plates | 4 | | |
| **45/30 ramps, 12 plates, bar 1 turn** | 1 | 32.6 m | 127.1 m |
| The same, bar 2 turns | 0 | 33.2 m | 129.5 m |

The car is delivered with the row in bold: 4 spins in the 40 cases that were not used for choosing. Stiffer springs, set to the same height, stop the sinking (race springs: 42 and 52 mm instead of 28 and 34 at 280 km/h) but make the spin more likely, 17 of 20. The packers of the bump stops only touch from about 280 km/h on.

The other orders are set up in the same way, each with parts that a mechanic can fit. Spins of 40, hands held still, in the cases for choosing and in 40 fresh ones that were fixed before the first run:

| Order | Before | Now | Fresh cases | What changed |
|---|---:|---:|---:|---|
| Standard | 22 | 4 | 4 | see above |
| Dry sprint | 11 | 3 | 1 | 45/30 ramps instead of 30/60, bar 2 turns |
| Endurance | 7 | 2 | 3 | bar 2 turns |
| Track day | 16 | 3 | 3 | camber and rear toe of the dry sprint, bar 4 turns, rear tyres 1.5 instead of 1.6 bar |
| Qualifying | 27 | 3 | 4 | the same, and four-piston calipers at the rear: six pistons there had been the wrong part |

Medium tyres in front stop the spin too, but then the built-in driver runs wide of the road at Hatzenbogen in one run of three: the front of such a car answers late, and he relies on it.

**Is the shift plausible?** At the clearances before and after the dip (49/67 and 27/77 mm at the axles) the skin alone has 32.7 and 40.1 % of its load in front: .43 points per mm at the front and .33 at the rear. The front gains 350 N, the rear loses 140 N. It hardly depends on the smoothing of the skin: 7.8, 7.4, 7.4 and 6.8 points for 3, 4.5, 6 and 9 cm. The orders hold over that range (spins of 40 at 4.5, 6 and 9 cm: standard 7, 6, 4; sprint 2, 3, 1; endurance 5, 2, 2; track 3, 3, 2; qualifying 4, 3, 2). The published map of a Le Mans prototype in low-downforce form gives 43.4 % at 15/25 mm and 44.9 % at 15/31 mm, .25 points per mm at the rear ([theracingline.net](http://theracingline.net/2018/race-car-tech/race-tech-explained/aeromaps-wind-tunnel-testing-and-cfd-part-1/)). A development engineer's page calls GT cars about twice as sensitive to ride height as such prototypes, without data ([automotivepapers.com](https://automotivepapers.com/2023/05/07/aerodynamic-development-of-grand-touring-cars/)). No measured value per mm of front clearance was found, so the front figure is unconfirmed.

**Wind from the side.** With the flow about the whole skin the air turns the car into its slide: at 10 degrees and 33 m/s 390 N m about the middle between the axles, a coefficient of .0104 per degree with 2.0 m² and the wheelbase. Without the skin it was slightly the other way. A study at Chalmers varies this gradient from .006 to .011 for passenger cars ([Unsteady aerodynamic effects on the driving stability of passenger vehicles](https://research.chalmers.se/publication/534820/file/534820_Fulltext.pdf), read only as a search extract, reference length not checked). The answer of the car to a flick of the wheel at 115 and 180 km/h is as well damped as before, with the hands held and off the wheel. But hands that answer late weave sooner.

How late hands may be, on the dry straight at 18.0 km: a person who aims the car at the point of the line one second ahead, as it was seen some time ago, and turns the wheel there with the arms of `engine/hands.cpp` on a circle through that point. A flick of the wheel (5 and 8 m/s², from three places) starts it; standard car, 14 s. The delay is the time from seeing to the first push. The arms then need about .06 s more, which is not counted.

| km/h | Swings die away up to: before, first skin, now | The car is lost from: before, first skin, now |
| --- | --- | --- |
| 150 | .19 s, .18 s, .19 s | .46 s, .30 s, .44 s |
| 200 | .18 s, .18 s, .19 s | .50 s, .24 s, .48 s |
| 250 | .25 s, .13 s, .23 s | .54 s, .15 s, .48 s |

Before is 5c9ce57, without the air on the skin. First skin is 5cffa20, with its tile fault and the old orders. Now is 72b1dde with the starter. The first column is the middle of six runs, which spread by .02 s, at 250 km/h by .1 s. The second is the first delay in steps of .02 s that lost the car. So between .2 and .45 s expect a car that weaves and is still held, as before the skin. A screen, a radio pad and Wi-Fi count towards this delay. These hands do not think ahead; a practised person does and has more room.

That is the bare push. What a person at the keys drives with are the firm hands of `car_hands`, which turn the wheel only while a key is down. The same person with two keys, pressed whenever the wheel is more than .014 rad of steer from where it should be, lost the car in none of the 468 runs with up to .6 s of delay. What stays is a small weave that hardly depends on the delay, because keys never meet the angle exactly. Greatest yaw rate between 9 and 14 s after the start, the worst of six runs, deg/s:

| km/h | Bare push: .1, .2, .3, .4, .5 s late | Two keys, firm hands: the same |
| --- | --- | --- |
| 150 | 1.4, 3.5, 11.2, 18.5, lost | 2.5, 1.8, 2.9, 3.3, 3.9 |
| 200 | 1.7, 3.4, 8.7, 14.4, lost | 1.6, 2.4, 1.9, 2.0, 3.0 |
| 250 | 1.7, 2.8, 6.6, 11.7, lost | 1.5, 2.2, 2.4, 2.4, 2.5 |

The flick that starts it is the same wish in both, but firm hands follow it more slowly, so their car is upset less. This is a straight; it says nothing about a late hand in a bend.

**Soft rear springs as delivered.** The yaw moment of the air on the skin takes away most of the room for late hands. Measured with the person of `test_human.py` among five others on the first 1.8 km, 60 s, 35 to 43 m/s in long bends; lost means more than 34 degrees of slide. The delay is that of the driver's law, without the time of the arms.

| Car | Lost at .085 s | .11 to .145 s | .17 and .19 s | Spread of the steering angle, 18 to 27 s |
| --- | --- | --- | --- | --- |
| Before the air on the skin (GitHub, bad2c22) | 0 of 6 | 0 of 2 | 1 of 2 | .019 |
| Standard springs behind | 5 of 6 | 2 of 4 | | .04 to .24 |
| The same without the yaw moment of the air | 0 of 3 | 0 of 2 | 1 of 1 at .17 s | .021 |
| Soft springs behind | 0 of 6 | 0 of 6 | 0 of 4 | .019 to .029 |

With soft springs the tail sinks more at speed. The front axle then carries 30 % of the downforce instead of 34 % at 144 km/h and 23 % instead of 32 % at 252 km/h, so the car understeers more in fast bends. Laps of four drivers stay the same: Push 484.5 s in the mean instead of 484.6 s, Balanced 493.1 s instead of 494.8 s. Of 40 brakings in a bend with the hands held still (220 and 380 m) it spins in 7 instead of 10. Three more degrees of wing alone are calm up to .135 s and not beyond. Track day and Qualifying take the soft springs over and are calm; Endurance also needs 6 degrees of wing instead of 3.

The table was measured before the automatic decided first (below). With it, soft springs lose 0 of 6 at .085 s, 0 of 6 at .145 s and 1 of 2 at .19 s.

**Known red: `test_air.py`, `test_front_stays_loaded_at_speed`.** The test wants more load on both axles at each step up to 340 km/h. With the soft springs the air presses the front axle with 2,822 N at 295 km/h, 2,818 N at 310, 2,780 N at 324 and 2,686 N at 338. The car does about 313 km/h on the flat, so within its own reach it lacks 4 N. Less wing (the standard car has 4 degrees) does not solve it:

| Wing | Front load, N at 295, 310, 324, 338 km/h | Lost at .085, .145, .19 s, 2 seeds each | Incidents by touch at pace .70, 3 laps | `test_parts_of_the_floor`: downforce without the wing at most 82 % |
| --- | --- | --- | --- | --- |
| 4 degrees | 2822, 2818, 2780, 2686 | 0, 0, 1 | 2, 0, 1 | green |
| 3 degrees | 2989, 3001, 3007, 2960 | 0, 0, 1 | 1, 2, 0 | red, 82.1 % |
| 2 degrees | 3168, 3195, 3254, 3274 | 0, 0, 2 | 2, 1 (2 laps) | red, 83.0 % |

**Ride height does not cure it.** The soft springs let the tail stand at 75 mm instead of 83. Higher perches bring the balance back, and the swinging with it (delays as above, 2 seeds each):

| Perch turns, front / rear | Standing, front / rear, mm | Front share at 250 km/h | Lost at .085, .145, .19 s |
| --- | --- | --- | --- |
| 0 / 10, as delivered | 58 / 75 | 23.4 % | 0, 0, 1 |
| 0 / 13 | 58 / 82 | 27.6 % | 0, 2, 2 |
| -.5 / 13 | 57 / 82 | 29.2 % | 2, 2, 2 |
| 0 / 14 | 58 / 84 | 29.1 % | 2, 2, 2 |
| -.5 / 14 | 57 / 84 | 30.5 % | 2, 2, 2 |
| -1 / 13 | 56 / 82 | 30.9 % | 2, 2, 2 |

What calms the car is the smaller share of the front, however it comes about.

**The automatic decides first and pulls a tenth of a second later.** It used to change in the very step in which the revs crossed the mark. On a bumpy road nobody can foresee that step: from 6th to 7th the forecast was off by up to .39 s, and the hand on the wheel came .03 s before the gear or not at all. Now `Car::decide` settles on a change when the revs will reach the mark within .1 s, or have reached it, and asks for the gear .1 s after. From then on `change_due` is exact. While the driven wheels spin the finger rests on the paddle. The change is dropped if the speed has gone 4 % the other way meanwhile. In a full lap the revs stood at the limiter for 12 of 21,264 ticks, before for 10 of 20,930. Eight laps each of four drivers: Push 483.8 s in the mean, before 484.5 s; Balanced 492.4 s, before 493.1 s.

**The Wet order lets the driven wheels slip 4 % instead of 8.** With 8 % the person of `test_human.py`, alone in the rain for 60 s at .65 of the dry speeds, lost the car in 7 of 12 drives, in dd92b2b in none of 12. A tyre that slips 8 % along has little grip left to the side. With 4 % it is none of 12 at .65 and none of 12 at .75, where dd92b2b lost 4 of 6. With five others around, 2 of 6 at .65 (dd92b2b 3 of 6) and 6 of 6 at .75, as in dd92b2b. Open: in the 6 drives at .65 with others this car had 12 incidents, dd92b2b 6; nobody has looked for the cause yet. Why 8 % was enough for dd92b2b is not settled: the car also stays on the road without the air on its skin, while springs, wing, weight, differential and the yaw moment of the air changed it only partly or not at all. The new engine gives more torque at low revs, which was not tried alone.

**A foot on the clutch.** Wheels that turn against the gear, as in a spin, would drag the crank to a standstill. The computer of the gearbox opens the clutch before that. `car_clutch` gives the pedal as well, and whoever drives can press it. The built-in driver does so as long as the car goes round (`driver.py`), a person with the space bar, an agent that steers by itself with `clutch`. Before the computer did it, the engine died in 11 of 320 spins without the foot and never with it. The gearbox still works the clutch by itself to pull away and to shift. What stands stays standing until somebody presses the starter.

**The starter.** `starter.cpp` puts the battery, its cables, the lugs under their nuts, the starter motor and the pinion against the friction of the engine and the gas in its cylinders, angle by angle. The computer gives fuel and spark once it has followed the crank for two turns above 60 a minute with at least 6 V. A sound warm car turns at about 250 rpm with 140 A and 11.8 V and runs after .5 to .6 s. A lug that lies loose under its nut (3 N) leaves 143 rpm at 7 V, in which the computer falls out: it turns and does not start. The motor follows the limits for a 1.4 kW starter with reduction gear in a workshop manual of 1999 ([Subaru Impreza, section 6-1](https://ludicrous-speed.com/automotive/impreza/fsm/Impreza-1999-2000/Electrical.pdf)): at 11 V free at least 3,000 rpm with at most 90 A, at 7.7 V and at most 300 A at least 9.8 N m at 1,000 rpm, held at 4 V at most 980 A and at least 23 N m. The resistance of the battery (4.5 mΩ lead, 3.5 mΩ lithium), the film on the lugs, 60 rpm and 6 V are estimates in the range of handbooks. Not in it: the current spent on starts, the heat and the inertia of the armature, and the cold of the battery.

`car_starter` is a finger on the button. The built-in driver notices the silence after half a second, holds it for up to 6 s, waits 4 s, and gives up after three tries. In 320 spins without a foot on the clutch every car drove on. A person has I, X on a gamepad or a button on the glass; an agent that steers by itself has `starter`. A spec without lugs (`lug_n` 0) says nothing about starting, and its engine comes running.

## Drive shafts

The shafts are 33 mm bars, .41 m long, the size that owners report for a Corvette ZR1 with more torque. They twist off at 5,363 N m. In first gear the engine puts 3,847 N m through each one. The 30 mm bars before them failed at 4,029 N m, only 5% above that, and snapped when the first gear went in at 28 m/s. Now the crank overspeeds there instead and bends eight valves.

**Limits of the balance.** Seams, shut lines and the wakes of the mirrors are not in the skin. The flow follows the present position at once; eddies have no memory. A panel that has left the car flies as a body with its own air, without the wake of the car.

**The air for the smoke.** `airflow.cpp` uses 88 × 46 × 168 cells of 6 cm. The Reynolds number is about 3,400 by the length of the car, against 20 million in reality. If a shape makes the calculation blow up, it runs again with air four times as thick. Wings and splitter are one or two cells thick, slanted skin is a staircase, the gap under the floor is about one cell, and the car fills about 13% of the section. For the standard car the calculation gave a drag area of 3.2 m² against 0.71 m² on the balance of that time, and a lift area of 1.9 m² upwards against 1.12 m² downwards, while the body was 2.2 m wide. In a wider tunnel it is 2.7 m². After longer time it is 3.4 m² of drag area and 2.9 m² of lift, so the picture is an early mean and not a settled one. Taking the wing off costs 0.41 m² of downforce on the balance; the coarse air misses it and shows 0.06 m² less lift. No force of the car, no number on the balance and no advice of the agent comes from it.

## Saving a world, and the grip in use (branch `laws`)

- `World.world_save()` returns the whole world as bytes (64 kB for three cars, 4 ms), `World.world_load(data)` puts them into a world with the same road (8 ms). The run goes on exact to the bit; `test_saved.py` compares 60 s of three damaged cars in the rain with a second process that loaded them. The setups are saved as specs and built again, everything else in a car as it lies in memory, so a new field cannot be forgotten; a new field of `World` stops the compiler in `engine/save.cpp`.
- The header holds a format number, a fingerprint of all headers and `.def` files, one of the whole engine with its compiler, and a checksum. A file with another layout is always refused, one from an engine with other laws unless `exact=False`. The bytes of the drivers, the weather and the workshop are not in it: they live in Python. Only load files that this program wrote.
- `World.car_grip(i)` gives for each tyre the force ahead and to the left, the load, the greatest force that this contact could give now (temperature, water, dirt, load, wear), the share in use and the share of the contact that slides. The tick stores six numbers; the rest is worked out when it is asked for (6 microseconds). Beyond the peak the share falls slowly again while the sliding share stays near one, so look at both. The greatest force belongs to the present sliding speed; it adds the peaks of the three strips of the tread, which do not quite fall together, so it is a few per cent too high on a leaning tyre.

## Engine, turbochargers and cooling (branch `laws`)

The drawn torque curve (540 N m at 6,000 rpm, falling to 300 at 9,800), the shares of each pipe and the constant heat transfer of the radiator are gone. What replaces them:

- **Pipes.** `engine_breath` (`engine/motor.cpp`) follows air and gas through filter, compressor, intercooler, throttle, runner, manifold, turbine, downpipe and silencer. A part has a loss in ram pressures and a bore (`pipe=(loss, m)`, estimates for such parts). The result is the pressure at the valves at 16 speeds, and the share of the boost that the turbines can hold.
- **Cylinders.** `engine_cylinder` runs the four strokes between these pressures. The computer lights the charge as early as 98 octane allows; at 2,000 rpm and full boost it waits 23 degrees longer than would be best, at 9,000 rpm 4. The adjuster for ignition shifts the spark from there.
- **Engine.** `engine_motor` adds eight cylinders and takes off what rubs: 53 N m at 2,000 rpm, 66 at 6,000 and 83 at 9,000. It is worked out once without boost and once with it; the running engine goes over between the two with the pressure in its plenum.
- **Turbochargers.** `blow` turns the impellers by the power of the gas and lets them fill the pipes, coolers and plenum. Size gives choke flow, inertia and nozzle. The gas in front of the turbines is 910 to 950 °C hot at full power. A closing throttle opens the blow-off valve.
- **Heat.** What the cylinders and exhaust ports give to the walls goes into the coolant, 11 % of the fuel's heat at full load. Radiator, oil cooler and intercoolers are finned cores between the air that the ducts bring (`core_air`, from the pressures on the skin) and the flow of pump or charge. The metal of the intercoolers stores heat. A thermostat opens over 10 K from its own temperature.
- **Side radiators.** They were drawn and weighed but had no use. The front radiator alone cannot cool this engine: in the first lap the coolant went over 126 °C. With both side radiators in the circuit it stays below 100 °C. Their ducts cost .015 m² of drag area.
- **Mixture and plugs.** Below .8 bar in the plenum the computer burns the correct mixture, above 1 bar the one in the map. The tip of each plug has a temperature: over 950 °C it lights the charge too early and melts the piston, below 500 °C soot stays on it.

**Compared with published engines.** 648 N m and 482 kW at .8 bar; 566 N m or 444 kW at 7,500 rpm. That is 162 N m and 111 kW from a litre at 7,500 rpm. The McLaren 600LT (3.8 l, two turbochargers) has 163 N m and 116 kW from a litre at the same speed. Without boost 398 N m, 12.5 bar of mean pressure. The old curve had 135 N m from a litre and fell much too early.

**What the lap says.** Standard car in Push 488.1 and 484.6 s before, 481.6 and 477.5 s now. Standing start to 100 / 200 / 300 km/h in 4.0 / 9.3 / 21.6 s, before 4.2 / 10.9 s and never.

**Drag of the engine and the brakes.** Off the throttle at 119 km/h in fourth the car slows with 1.17 m/s², with the drawn friction .80. That pull acts on the rear wheels only. With the hands still in a bend of 300 m at 96 % of the grip and half the pedal, the car then turned round in 4 of 8 cases. The balance bar as delivered therefore stands one turn further to the front (49 instead of 47 % of the rod's force): none of the 8, and the same stopping distance within a metre. The settings of the orders in `builds.py` were moved by one turn so that their cars brake as before.

**Estimates.** Losses of the pipes, 1,150 K in front of the turbines for the table, efficiencies .74 and .72, bearing loss, rotor inertia, coil voltage 30 kV and its scatter, 230 W/(m² K) on the louvres, share of the walls that the fuel's incomplete burning takes (14.5 %), fan .45 m³/s, water pump 250 l/min at 6,000 rpm. Pipe waves and pulses in front of the turbines are not computed, so a log manifold does not spool earlier here.

## Brakes, air and water (branch `laws`)

- **Pedal.** The foot is a leg (`Limb`): at most 1.9 kN and 2 m/s (estimates), so a soft pedal with gas in the lines takes longer. The pedal ends on the floor when the pistons are at the end of their way.
- **Brake heat.** Disc, pads, caliper and fluid are heat nodes in `engine/brakes.cpp`. The fluid boils by its own vapour pressure. It takes up water with use, 3 % in 300 hours on the road, which lowers its boiling point from 312 to 205 °C (data sheet of the racing fluid that the car carries). With a road fluid of the legal minimum, 230 °C, the front circuit boils in the second fast lap (before the correction below).
- **Where the heat of the caliper goes.** The new areas of the discs, without the vanes counted twice, made the discs some 160 °C hotter, and in lap 4 of a stint the fluid of a sound standard car boiled at 312 °C. The fault was not the disc but the way out of the caliper. It had only its skin, taken as a smooth plate along the stream. It is a blunt block in a cross wind (Churchill and Bernstein), and it sits on the upright with two aluminium feet, which carry heat into another 4 kg of metal in the same wind. The upright is now a heat node of its own. Front fluid at the end of laps 1 to 4 (Push, 80 kg of fuel, two seeds): 153, 238, 287, 310 °C before, 133, 175, 190, 199 °C now. Discs reach 790 °C in the first and 870 °C in the later laps. Brembo gives 300 to 750 °C as the working range of iron discs, so they still run hot; no measured value of a car like this was found. Feet, areas and the share of the wind behind the wheel are estimates. Fluid at the end of its life, with 3 % of water, still boils in lap 4 (197 °C as a mean, one run), and that car left the track: that is what flushing it is for.
- **Balance.** From 130 km/h the bar three turns to the rear stops 1.5 m earlier, and the front wheels still lock first on a straight road. In a bend of 100 m at 7.5 m/s² with still hands (after ISO 7975) that setting swings the tail out by 24 to 34 degrees; as delivered it stays below 9. The delivered setting stays.
- **Air.** `world_air` gives temperature, sea-level pressure and humidity. The pressure falls with height, so on this circuit (340 to 627 m) the air is 4 to 7 % thinner than at sea level. A test drive and the tunnel use 20 °C and 1013 hPa. A race has a day of its own (`weather.day`), and each driver tries his car in it.
- **Used tyres.** `tyre_used` is what earlier drives took of the tread. Grip follows the whole life of the tread, 23 % at its end (estimate), and the grooves are as deep as what is left.
- **Dry tyres** are track tyres for the road: 5 mm, 15 % grooves, ribs of 40 mm. From 100 km/h in 1 mm of water the standard car stops in 54 m; a tyre of this kind was measured at [47 m](https://www.tyrereviews.com/Tyre-Tests/2026-AutoBild-Track-Day-Tyre-Test.htm), a slick at more than twice that. Worn smooth, the standard car needs 280 m.
- **Rear wheels** find the film that the front wheels left, as far as they follow in their track. In a slide they meet the full film.
- Water also cools the tread at every touch (contact of two semi-infinite bodies). Contact cooling by a dry road is not computed.

## The laws of `laws` on the parts and screws of `wear`

- **Air on a screw.** A door, a clam or a window is one curved region of the drawn skin. Its resultant does not point along its face, nor does it act in its middle. Six numbers (force and moment) now go to its fastenings, before it was two for each flat facet.
- **Wear in the new laws.** Worn electrodes stand further apart and are round: at the end of its life a plug asks for a third more voltage (estimate) and a coil gives 40 % less (estimate). Each alone costs under 1 % of the torque, both together make the engine misfire. A worn water pump moves a quarter less water, not less heat by a fixed share. A wheel bearing with play pushes the pads back by four times that play (lever lengths, estimate), and the pedal has to go that way first. The brake fluid has one law for boiling, with the water that ageing puts in it.
- **A saved world** holds every screw, part, strap and fallen body. `save.cpp` walks through the fields and refuses to save if one was left out, so a new field cannot be forgotten.
- **How exact a strike is.** The highest single load on a wheel bearing rings between wheel and links and jumps by several percent with the step or with 0.5 km/h. The greatest mean over three swings of the wheel on its links (7.3 ms, from their mass and tubes) converges: at the contact step of 0.125 ms it is within 2 % of that at a quarter of it. At 0.5 ms, which no contact uses, the rear bearing reads 4 to 7 % high from 172 to 188 km/h at 5° (5 to 7 % before the suspension was moved, up to 10 % in dd92b2b); the 3.8 % that stood here came from 180 km/h alone. The old check (180 km/h at 5°, 99 to 101 at 25°, 5 % for the first step) fails on dd92b2b as well: 7.9 % at 5°, and 9 % at the contact step at 25°. The new one (172, 180, 188 and 85, 90, 95 km/h, 10 % for the first step) reads there 6.4, 1.4 and .3 % at 5° and 6.3, .7 and 0 % at 25°. What stays open to chance is a link that is loaded just to its strength. At 99.5 km/h and 25° one parts after 41 to 44 ms at three step sizes and after 72 ms at the finest.
- **Laps** (Push, dry, left door; before the merge in brackets): everything tight 483.3 s (484.3). Six bolts at 60/30/10/0 %: 483.3/485.1/484.7/484.4 s. One hinge without bolts 483.5. No bolt in the hinges 484.9 (485.0), the door swings out to 49 degrees. Nothing screwed to the car: 482.6 (483.6), the door is out after .2 s. No bolt in hinges and striker: the door hangs 22 cm out on its strap, and at Breidscheid the car turned round under braking and hit the barrier (486.1).
- **One screw for road and garage.** The head bolts used to give way in Python, and only for steps above 6 % of the full clamp, so the result hung on how finely somebody turned. Now the gasket remembers what it has borne at each bolt: beyond that it gives, below it is stiff. In the first round the bolts that went first lose up to a fifth, in the second nothing moves, whatever the slices.
- **Left out so far:** which screws have a washer (the catalogue does not say), prevailing torque of a nylon ring on the way on, bending of the shank by a crossed head, damage to the thread in the part after the screw has been replaced.

## What the engine costs (branch `laws`)

Six standard cars with their whole skin and all joints, one core of the EPYC 7702P at a load of about 130 on 128 threads. Times on a busy machine vary by 15 to 30 %, so instructions are given too where they were counted.

| | Before | Now |
|---|---|---|
| Six cars, 60 s on the circle (limit 4 CPU s) | 4.5 to 4.9 s | 3.3 to 3.6 s |
| Pile-up at the rail, worst half second (limit 1 of real time) | .94 to 1.10 | .56 to .69 |
| One car with its driver, 90 s of the lap, the whole room | 3.6 s | 2.9 s |

- **Vectors in one register.** A `V` holds a fourth, unused number, so that sum, dot and cross product need no sorting with clang and AVX2. The results are the same to the bit as in the plain form. `sizeof(V)` is 32 in every build, because solved shapes are kept in files: never copy it as three numbers.
- **Four wheels side by side.** While none is loose or locked, the four wheel carriers go on in one pass of four lanes, again the same to the bit.
- **Air by the way it travels.** The air on a car is worked out again after .38 m of air, at most 12 ms, at once when the flow has changed by a quarter of a percent, and every hundredth of a radian in a turn. Before it was every 4 ms, and in every step for a car that spins. Against air in every step (0.5 ms), ten seeds with two laps each: standard +.16 ± .14 s, track -.21 ± .14 s, qualifying -.01 ± .14 s; (measured with .5 % in place of .25 %); no trip in either; 320 spins without a foot on the clutch: all drive on in both.
- **Rim against the rail.** The lip, web and base found their balance with up to ten halvings per Newton step. Now chords of the slope lead there. In a pile-up a few contacts per car never came to balance: the base was taken below its own fold, where nothing pushes back, and crept. It now stops at the fold, and all 114,000 contacts of a pile-up settle within 12 steps. That changes single crashes, as any change in the last digit does.
- **Parts in their place** are passed over at once when the garage asks which have moved, and the state of a car is unpacked in half the time.
- **Above 310 km/h the car ran in two ways; that was a fault of the law of the gap.** With the tail low the old law let the air run on although it had lost more than it had, and pulled up to 37 kN out of a gap of 16 mm (physics/LAWS-panel.md, Low gaps). Now there is one way: in the tunnel, on its springs, the standard car has 4,833 N in front and 9,262 N behind at 310 km/h, 5,036 ± 72 and 10,716 ± 106 N at 353 km/h, and the same again within 4 % on the way down. On the road the old law only gave blows of up to .08 s and 23.6 kN behind on bumps; they are gone.
- **Behind the rail the ground is the drawn one.** Before, the height of the road went on sideways without end, so wrecks hung in the air or lay under the hillside. `land.cpp` now makes the same triangles as the page from the same files: the hills (terrain.bin), the blend and the banks of the first 50 m, the seams where two parts of the circuit meet, the level ground beside the pits. It takes the middle of the road in whole centimetres and the limits of the seams in single precision, as the page does; without that a few places in ten thousand lay on another triangle, up to 4.6 m off. At 77,000 random places up to 200 m behind the rail the two differ by 6 mm at most, which is the fine roughness that only the engine has (`test_land.py`, with a copy of the page's heights for machines without Node.js). The road, the verge and the kerbs are worked out as before, to the bit. From .7 to 1.2 m behind the rail the verge goes over into the land without a step or a kink; behind that the triangles have edges, as drawn. Of 824 cars steered into the rails at 65 and 85 m/s, 221 came to rest behind them; their origin lies between .27 m under and 1.23 m over the drawn ground (a car on its roof has it a metre up). Before, that was -17 to +44 m. The land is made once in a tenth of a second and shared by all worlds. Cars that tumble down the hillside cost about 6 % more than before, cars on the road nothing.
- **Forest floor** (`surface` 3) and grass (2) are told apart by the map of the woodland, one bit every 5 m (`race/assets/cover.bin`, made from the page's `wood.webp` by `tools/build_cover.py`). Both yield by the same law of soft ground with the same numbers: no measured grip of tyres on forest floor was found, so none is claimed.
- **What is said about a crash is what happened.** The engine kept 512 contact records and wrote one for every point and step, several hundred in 12 ms; read every 25 ms, half of a hit was gone, so hits looked half as hard as they were. Now each two that meet have one record with the impulses added up and the fastest approach. Also missing were the push while two are held against each other and spring back, and what the rail gives to a wheel that is off but still jammed in its arch: up to 23 of 32 kN s. In ten drives into the rail at 65 and 85 m/s the impulses named now agree with the momentum that the shell loses square to the rail (9.9 to 39.7 kN s; within 15 %, median 7 %), and the fastest approach with the speed of the car into the rail. The motion of the cars is the same to the bit; speed, angle, crush and energy lost had been about the same all along.
- **`jolt`** is how much the speed of the shell has changed within about the last fifth of a second, as a vector and without gravity. Added up as plain numbers the impulses of rail and ground say too much when both squeeze the car (44 m/s where its speed changed by 22). Whatever asks what people in the car go through should read `jolt`.

## Where the screws sit

The parts lists give the axis of a screw and roughly where its head is; the drawing says where metal ends. The engine used the listed place and the page moved some heads onto metal by itself, so the two differed. `tools/places.py` now slides every head along its own axis onto the metal that it clamps, by one rule (`parts/placing.py`, `settle`), and writes `parts/places.json`: id and place in m, plain data for engine, garage, page and any C++ program. `test_assembly.py` fails when a part has changed and the file has not. Screws of a hinge, striker or strap stay: they sit on that piece and the panel only covers them.

592 of 1,182 heads moved, 489 by more than 1 mm, 154 by more than 5 mm, 42 by more than 10 mm. Length, stiffness and clamp of a screw come from its nominal length and stay as they were; only lever arms change. Careful lap 494.05 s and downforce at 300 km/h 13,572 N, both unchanged (lap measured before the hinge, striker and strap screws were left out of the rule). Of 266 parts 13 now slide at a load more than 5 % different: balance bar +83 %, timing sprockets +14 to +15 %, dashboard +17 %, blow-off valve -19 %, loom -10 %, door beams -6 and -8 %, upper canards +7 and +8 %, coil 2 +7 %. Wheels, calipers, wing and door joints are the same.

`parts/hollow.json` lists 400 screws whose thread meets no drawn metal of the part that they go into. There the drawing has to be put right; `python3 tools/places.py --release` fails until the list is empty.

## Bolts of the bearing caps

A bolt of a main cap used up 15 % of its life in one fast lap. Three things were wrong, none of them its strength:

- **The load** was 2.6 times the inertia of a piston, 75 kN at a cap, to and fro. The bearing law (`engine_bearing`) gives 23 to 30 kN down, once a turn and never back, and 17 to 22 kN to either side. Checked by hand: 100 bar on 58.1 cm2 are 58 kN, which is what that law finds on a rod at 1,000 rpm; half of it at 45 degrees is 20.5 kN, and the neighbour adds the rest. At 7,000 rpm the piston takes 17 kN off that, at 9,000 rpm 29 kN. `test_careless.py` compares the loads with the law. The pull on a rod cap also had no counterpart on the rod: once the caps were slack, eight rods pushed the crankshaft down with more than 100 kN that nothing makes.
- **The share of it that a bolt feels** was a fifth for every screw. Now it follows from the stiffness of its shank and of what it clamps (`pull_share`), and once the faces part a bolt feels all of the pull.
- **A screw in motion** only tired while its faces slid. Now each swing of its stress counts (`Screw::swing`). By hand, tight and in motion the same pull costs the same life.

A journal is drawn standing in its cap, so the two never touched, and a crankshaft with slack caps fell 8 mm through them. Journals, shells, rods and camshafts now meet in their bores (`Tie::bore`), and bearing caps sit in a register or on dowels, with the fit of a spigot instead of the room of a bolt hole.

One lap in Push (20.8 km), all twenty bolts of the main caps at a share of their clamp; km by the hardest worn bolt, if it went on evenly:

| Clamp | Life used in a lap | About | What the caps do |
|---|---|---|---|
| as prescribed | .00012 (side bolt) | 170,000 km | nothing moves |
| 50 % | .0013 (side bolt) | 16,000 km | hold; the joint opens to the side |
| 40 % | .0004 | 50,000 km | work in their register by some .04 mm |
| 33 % | .0005 | 45,000 km (two laps) | the same; one side bolt lost half of its clamp in the first lap and kept the rest in the second |
| 20 % | .032 (side bolt) | 650 km, less as the clamp goes | the same |

At 40 % the bolts last longer than at 50 %, because the register then takes the push from the side instead of the side bolts. The main bolts do not open at a third: gas pulls 24 kN at two bolts that still clamp 36. So a third of the clamp does not break bolts soon, as was expected. Below about a fifth it goes fast. What is **not** there: wear of the register and of the bearing by a cap that hammers.

Others by the same law, share of their life in that lap: rod bolts .00009 (230,000 km), hub nuts .00002, flange bolts of the wheel bearings .00027 (77,000 km), wheel nuts, flywheel and head bolts below 1e-10. Rod bolts at a third of their clamp: the engine is lost after .8 km.

What a screw clamps decides its share of a pull, from .04 for long bolts in steel to .29 for short ones in light alloy, half of them below .19. In plastic it presses on a steel sleeve. With bare plastic under the heads the share came to .9, and a light bump broke the two screws of the washer tank.
