# Absolute performance of the assembled car

## Lap times on the real road

The road used to be 12 m wide everywhere. Since the change to the measured width (8.9 m on average) and to a driver with human reactions, these lap times are valid. **All other lap times on this page were measured on the 12 m road with a driver who felt every slide at once.** Accelerations, braking distances and skid pads do not depend on the road.

| | Standard | Track order | Qualifying order |
|---|---:|---:|---:|
| Ideal flying lap | 7:58.1 | 7:30.0 | 7:26.5 |
| Driven flying lap, Push | 8:14.7 | 7:45.7 | 7:44.7 |
| Driven flying lap, Balanced | 8:23.3 | 7:54.8 | 7:52.7 |
| First lap of two from the rolling start, Push / Balanced | 8:16.7 / 8:23.9 | 7:48.5 / 7:56.2 | 7:46.5 / 7:53.2 |
| Hottest rotor in two laps, °C | 647 | 539 | 768 |
| Fuel for two laps in Push, L | 22.3 | 26.0 | 26.1 |
| Two-lap runs finished, Push and Balanced, four driver forms | see below | 8 of 8 | 7 of 8 |

The ideal laps come from `check_performance.py score`, the flying laps from [ideal.py](../../loop_benchmark/ideal.py) with one driver form each, the rotor and the fuel from two driver forms. The standard car finished 16 of 16 one-lap races in Push and 16 of 16 in Balanced as the player's car. The ideal lap became 12.8 s longer for the standard car, because the narrow road leaves less room to straighten the bends. Even the ideal lap of the qualifying order is 37 s behind the record of the GT3 RS.

**The qualifying order has changed.** The search had found an open differential, stiff rear springs, slight toe-out at the rear and more brake force there, for a driver without any delay. A driver who feels the tail 0.16 s late crashed it in 7 of 8 two-lap runs, mostly at Breidscheid. It now has the differential, the rear springs, the brake balance and the tyre pressures of the track order and slight toe-in. Measured again with that order: 0–100 / 0–200 km/h in 3.67 / 8.20 s, with 2 s on both pedals 3.58 / 8.11 s, 362 km/h top speed, 100–0 / 200–0 in 31.0 / 117.8 m, 1.08 g learned on the slow pad, 1.229 g in the plan at 200 km/h and 1.207 g in the steering pulse there, 239 kg of downforce with 34.9 % at the front. The columns for the qualifying order below describe the old one.

The comparison starts with a complete standard garage car, its installed screws, an 80 kg driver and 39 L of fuel. Dry conditions, no traffic or tow. The original measurements use game revision `74e1e68`. Peak material friction, sustained lateral acceleration, peak lateral acceleration during turn-in and the lap planner's learned limit are four different measurements.

## Production-car comparison

| Quantity | Corrected standard assembly | Porsche 911 GT3 RS (992) | McLaren 600LT Coupé | What explains the gap |
|---|---|---|---|---|
| Layout | 4.0 L mid-engine twin-turbo V8, RWD | 3,996 cm³ rear-engine naturally aspirated flat six, RWD | 3,799 cm³ mid-engine twin-turbo V8, RWD | Engine, turbos, mount positions and driven axle are installed parts. |
| Mass | 1,540.8 kg on track, 1,475.3 kg on DIN basis | 1,450 kg DIN | 1,356 kg DIN, 1,247 kg lightest dry | The game assembly is 25 / 119 kg heavier on the same basis. Its running figure includes an 80 kg driver and 39 L. The DIN comparison removes the driver and fills the 65 L cell to 90% at 0.745 kg/L. |
| Rated power | 391.5 kW, 265 kW/t DIN | 386 kW at 8,500 rpm, 266 kW/t | 441 kW at 7,500 rpm, 325 kW/t | The standard car matches the Porsche's power-to-weight ratio. The McLaren has 50 kW more and less mass. |
| Torque | 540 N m at 6,000 rpm nominal, 531 N m in a running pull | 465 N m at 6,300 rpm, 434 N m at peak power | 620 N m at 5,500–6,500 rpm, 562 N m at peak power | The garage previously missed two design vertices. Actual torque also depends on boost and charge temperature. The comparison-car torques at peak power use P = Tω. |
| Gearing | Seven sequential pairs, single clutch, 80 ms upshift | Seven-speed dual-clutch PDK, shorter overall gearing than GT3, 296 km/h in seventh | Seven-speed dual-clutch SSG | The game interrupts thrust on both shifts before 100. Its solver also used to slip under full clamp. |
| Tyres, front / rear | 265 / 305 mm, 20-inch rims, Medium all-round | 275/35 ZR20 / 335/30 ZR21, Michelin Cup 2 R on record lap | 225/35 R19 / 285/35 R20, Pirelli P Zero Trofeo R | The McLaren runs narrower tyres. Width, compound, load sensitivity and axle balance all matter. Our compound parameters are estimates. |
| Wheelbase | 2,800 mm | 2,457 mm | 2,670 mm | At equal acceleration and CG height the longer game chassis transfers less load onto its driven axle. |
| Distribution | 42.0% front / 58.0% rear, settled CG height 388 mm | Rear engine | Mid engine | The game figures come from the garage's part positions and corner scales. Matched, driver-on-board axle weights for the comparators were unavailable. |
| Downforce at 200 km/h | 195 kg equivalent, 26.4% front | 409 kg, active front and rear aero | About 64 kg from 100 kg at 250 km/h, assuming square-law scaling | Fixed panels give the standard car 214 kg less downforce than the Porsche. Its 0.707 m² drag area and tall seventh favour straight speed. |
| Brakes | 380 / 360 mm vented iron, six / four piston, 64.7% nominal front torque at 300 °C | 408 / 380 mm iron, optional carbon ceramics | Carbon ceramics, factory 100–0 in 31 m | The standard stop is 4.85 m longer than the McLaren's. Balance, ABS, pedal response and tyres limit the isolated stop. Ducts, lining and rotor heat capacity matter over a lap. |
| 0–100 / 0–200 | 4.17 / 10.91 s staged | 3.2 / 10.9 s, owner's comparison | 2.9 / 8.2 s | The launch is rear-adhesion and shift limited. The staged standard takes 6.74 s from 100 to 200, against 7.7 s from the supplied Porsche figures. |
| Top speed | 317 km/h | 296 km/h | 328 km/h | The actual high-rpm torque curve, ratio and drag set the ceiling. |
| Full 20.832 km lap | 7:58.1 ideal, 8:14.7 driven, on the measured road width | 6:49.328 record | No comparable full-course factory time used | Even the standard ideal is 69 s behind the Porsche. The driver costs a further 17 s. |

The GT2 RS with Manthey Performance Kit recorded 6:43.300 on the full course. Mission X is an electric concept with no equivalent production-car acceleration and lap data here. The reference figures come from Porsche's 2022 GT3 RS introduction and record releases, McLaren's 600LT technical specification and the owner's comparisons. Individual factory gear ratios, complete torque maps and measured tyre force surfaces were unavailable offline. [Porsche 911 GT3 RS](https://www.porsche.com/international/models/911/911-gt3-rs/911-gt3-rs/) · [McLaren 600LT](https://cars.mclaren.com/en/legacy/mclaren-600lt) · [Nürburgring official records](https://nuerburgring.de/info/nuerburgring/records)

| rpm | Standard nominal N m | Fifth-gear measured N m | Measured gauge boost |
|---:|---:|---:|---:|
| 2,000 | 380 | 265 | 0.24 bar |
| 3,250 | 440 | 433 | 0.80 bar |
| 4,500 | 490 | 482 | 0.80 bar |
| 6,000 | 540 | 531 | 0.80 bar |
| 7,500 | 496 | 488 | 0.80 bar |
| 8,500 | 439 | 432 | 0.80 bar |

Below spool speed the engine takes in less air. At full boost, compressing 20 °C air to 1.81 bar absolute gives a slightly warmer charge than the 310 K rating even after intercooling. The measured peak was 385.2 kW. The installed gear ratios are 3.08, 2.19, 1.63, 1.29, 1.03, 0.84 and 0.69, with a 5.14 final drive. At the nominal rolling radius of 343 mm the first two pairs give 73.5 and 103.4 km/h at 9,000 rpm. Loaded radius, slip and the automatic 8,700 rpm shift request bring both shifts below 100.

**Launch.** For static rear weight fraction λ, rear adhesion μ, CG height h and wheelbase L, straight-line equilibrium gives a/g = μλ/(1−μh/L). With λ = 0.580, h/L = 0.139 and effective μ = 1.10–1.20, this gives 3.75–3.39 s to 100 before actuator response, rolling losses, rotational inertia and gear changes. The same chassis would need average μ ≈ 1.26 to reach 3.2 s even before those losses. See Milliken & Milliken, *Race Car Vehicle Dynamics*, SAE R-146, longitudinal load transfer.

**Grip.** Medium's catalogue μ = 1.29 describes rubber at reference conditions. The sliding part of the patch uses a lower speed- and temperature-dependent coefficient. Outside tyres operate at higher stress. The front carries 42% of the static load and receives only 26% of the aero load, so the front can saturate first. At 200 km/h the standard car adds 12.7% of its running weight in downforce. The Porsche adds 28.2% of its DIN weight. At a common usable μ of 1.1, that difference alone amounts to about 0.17 g. A skidpad and a fast, banked or compressing bend are different tests. Across all corrections the standard 200 km/h steering peak changed by 0.002 g.

## Same standard car, same tests

| Measurement | Merged 74e1e68 | Corrected standard | Track setup | Qualifying setup |
|---|---:|---:|---:|---:|
| Total running mass, kg | 1,540.8 | 1,540.8 | 1,446.7 | 1,438.9 |
| Reference-charge peak kW / N m | 391.5 / 533 | 391.5 / 540 | 571.4 / 759 | 568.6 / 755 |
| 0–100 / 0–200 km/h, ordinary standing start, s | 4.44 / 11.34 | 4.28 / 11.03 | 3.72 / 8.26 | 3.68 / 8.11 |
| 0–100 / 0–200, 2 s on both pedals, s | No staged launch | 4.17 / 10.91 | 3.59 / 8.13 | 3.56 / 7.99 |
| Straight speed after 100 s, km/h | 312.9 | 317.3 | 355.7 | 360.9 |
| 100–0 / 200–0, m | 35.85 / 135.17 | 35.85 / 135.17 | 33.71 / 126.95 | 30.39 / 113.51 |
| Learned low-speed pad, g (includes the driver's 1.5% margin) | 1.039 | 1.057 | 1.091 | 1.207 |
| Planner lateral acceleration at 200 km/h, g | 1.082 | 1.085 | 1.252 | 1.318 |
| Peak acceleration during a 0.060 rad steering input at 200 km/h, g | 1.151 | 1.153 | 1.185 | 1.270 |
| Front share / total downforce at 200 km/h | 26.4% / 195 kg | 26.4% / 195 kg | 29.7% / 266 kg | 35.4% / 238 kg |
| Full-course ideal | 7:47.68 | 7:45.29 | 7:12.66 | 7:00.81 |
| Flying Push replay | 8:09.15, clean | 8:07.10, clean | 7:34.15, clean | 12:57.52 after an excursion |

The owner's 4.32 / 11.22 s can be reproduced starting at **1 m/s**. The same protocol now gives **4.15 / 10.89 s**. The standing figures start with the engine idling and the car at zero speed, include actuator and shift time, and use no rollout subtraction. Top speeds use a 6 km radius circle. Acceleration over the final five seconds was below 0.01 m/s² in every column. Brake distances start at the sampled speed crossing and use the same pedal and stop threshold on all builds. The planner interpolates its own steady skidpads by speed squared. The steering step samples a different operating point on the real course, over 450 ms. A driver maintaining a tight lane around a circle has a further steering and path-tracking constraint.

This table was measured before the engine was made of its real parts. With them the standard car still has 391.5 kW and 540 N m, the track setup 568.3 kW and 728 N m, the qualifying setup 565.8 kW and 712 N m. The peak torque of both setups fell because the effect of long cams now follows from valve lift and timing instead of a table: the track setup has 252 instead of 223 N m at 1,000 rpm and 562 instead of 581 at 6,000 rpm.

**How much is electronics?** During the old gas-only launch the crank reached the limiter with a partially engaged clutch. Under power in third the sequential impulse updates created a step-size-dependent speed error. Repairing the shared-inertia solve, the ECU table and the launch request recovers 0.16 s to 100 and 0.31 s to 200 from true rest. With the corrected standard car, a single change to the 50 ms actuator gives 4.23 s to 100, the long second gear 4.19 s, and the soft tyres alone 4.24 s. Turning TC off gives 4.16 s on this dry, straight test, with more slip and earlier shifts. With the former rpm-only launch clamp the track hardware held around 1,700 rpm for over a second. Reserving measured crank torque for spin-up removed this bog. Moving only the balance bar three divisions rearwards gives 35.14 / 128.86 m in the two stops. These are separate experiments. Adding their time savings would count overlapping effects twice.

**How much is the tyre or the aero?** On the otherwise standard car the existing soft set at the stock blanket setting gives a 7:38.86 ideal and 1.126 g learned at 200 km/h. Raising the blankets to 95 °C gives 7:37.21 and 1.133 g. Keeping the standard Medium and fitting the track order's passive front and rear surfaces gives 265 kg downforce at 200, 1.110 g and 7:42.02. With that aero, the warmer soft set reaches 1.216 g in the steering pulse. These changes influence balance, drag and the controller's usable slip as well as available normal force.

**Where the lap goes.** The same driver achieved 95.6% of the original ideal and 95.5% of the corrected one. The corrected flying lap gives up 6.4 s to path, 2.3 s in bend speed, 3.7 s on throttle and 9.5 s in braking, using the benchmark's successive substitutions. On the fixed ideal line, substituting just the qualifying build's measured pull reduces the standard ideal from 465.29 to 447.91 s. Substituting its braking as well gives 445.92 s. Using its measured lateral limits brings that to 420.81 s. The split depends on substitution order. It shows why extra engine output alone leaves a large part of the gap.

## What can be built and driven

[Track workshop order](track_setup.json) and [qualifying workshop order](qualifying_setup.json) are `variants` and `adjusters` for the existing service action on a new standard assembly. To install an order through the same workshop interface as the page, pass `dict(op="service", scope=[], **order)` to `Assembly.act`, where `order` is the parsed JSON. Both pass inspection using pre-existing parts. All 153 distinct orders in the final comparison grid were fitted through the production service action and returned an ideal lap. Earlier searches screened 303 combinations before that grid. The search varied the compound, rims, brakes, mass, engine internals, boost, gearbox, differential, aero balance, spring and bar rates, alignment, pressure, fuel and electronic settings. Continuous adjusters and the size of the catalogue make this a measured best among the tested combinations.

The track order uses the 45/60 plated differential, the soft rear springs, 15° rear wing, front extensions, open brake ducts, soft tyres and 39 L of fuel. The qualifying order used an open differential, lower front pressure and stiffer rear springs until it was calmed (see the top of this page), and still has 10° wing, six-piston rear calipers and 29 L. Both use the large turbos and intercoolers, lighter wheels and carbon ceramics. On the qualifying build the static 310 K crank rating is 569 kW. The fifth-gear sweep delivered 561 kW. At 2,000 rpm it delivered only 179 N m, against 265 N m for the standard turbos. A taller final drive buys straight speed and gives the engine more work to do off boost.

One catalogue addition uses the existing pad carriers. Ferodo publishes a mean coefficient of 0.54 over 200–850 °C on iron for its DS3.12 lining. Cold bite and wear remain estimates. On the qualifying hardware vented iron with the old race pad gave 7:01.74 ideal, the new lining gave 7:01.97, and drilled iron with the old pad gave 7:01.58. The new lining is useful for hot bite. [Ferodo Racing DS3.12](https://www.ferodoracing.com/products/car-racing/racing-brake-pads/ds3-12/)

The outright build still has only 58% of the GT3 RS's 200 km/h downforce and lacks its active front/rear aero, rear-axle steering and preselecting dual clutch. The garage offers softer rubber but supplies estimated material curves, without measured Cup 2 R, Trofeo R or racing slick force, camber and temperature sweeps. The lower front pressure of the outright setup helps the simulated pad and leaves less inflation margin for a kerb. No tyre manufacturer data support treating this as a real fitment or pressure recommendation. Installed width, rear bias and wheelbase belong to the chassis. Neither vehicle's published performance supplies a unique inverse solution for those tyre properties.

| Two consecutive dry laps, 41.664 km | Original standard, Push | Corrected standard, Push | Track order, Push | Qualifying order, Balanced |
|---|---:|---:|---:|---:|
| Lap 1 / lap 2 | 8:10.2 / 8:08.3 | 8:08.2 / 8:06.8 | 7:34.2 / 7:36.0 | 7:37.9 / 7:45.4 |
| Fuel used, L | 22.10 | 21.85 | 25.90 | 25.38 |
| Minimum remaining tread from 5 mm, mm | 4.797 | 4.791 | 4.527 | 4.535 |
| Hottest rotor, °C | 613 | 618 | 522 | 744 |
| Largest cumulative pad depth loss, mm per face | 1.385 | 1.403 | 1.148 | 3.286 |
| Peak oil / coolant, °C | — | 120 / 102 | 125 / 113 | 124 / 113 |
| Final hottest carcass, °C | 105 | 106 | 128 | 125 |
| Final engine health / incidents | 1.00 / 0 | 1.00 / 0 | 1.00 / 0 | 1.00 / 2 |

The qualifying car also finished two Save fuel laps cleanly in 8:22.9 and 8:29.3, burning 14.46 L with a hottest disc of 413 °C. The track build completed both Balanced laps cleanly in 7:41.8 and 7:41.9. Its 147 °C peak tread was a local, transient surface temperature. Its greater fuel demand and roughly twice the depth loss of the standard medium matter even though it keeps the brakes cooler. The qualifying setup's two Balanced excursions were both at Hohe Acht. From the rolling grid, Push crashed before completing its first lap. Another setup reached 7:07.66 ideal and completed a clean two-lap Push run, but ran wide from the separate flying start. The track order above completed all three replays cleanly. Deciding on a car from its best skidpad and pull alone misses this distinction. The pad/disc coefficients are empirical. Two laps measure depth and thermal load but are too short to establish a complete wear life.

## Reproducing the measurements

Run from the repository root with one BLAS thread and `CXX=g++`. Omit `--recipe` for the original standard specification on a given revision. Each test creates a fresh car. The independent ideal calculation uses the game's line, grade, crests, measured acceleration and combined-grip ellipse. The stint starts on the actual dry Room grid, at station 170. The flying measurement uses the different start and distance integration in `loop_benchmark/ideal.py`.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 CXX=g++
E=loop_transformer/engine
nice -n 15 python3 "$E/check_performance.py" straight
nice -n 15 python3 "$E/check_performance.py" straight --stage 2
nice -n 15 python3 "$E/check_performance.py" limits
nice -n 15 python3 "$E/check_performance.py" pull
nice -n 15 python3 "$E/check_performance.py" score --recipe "$E/qualifying_setup.json"
nice -n 15 python3 "$E/check_performance.py" flying --recipe "$E/track_setup.json"
nice -n 15 python3 "$E/check_performance.py" stint --recipe "$E/track_setup.json" --mode Push
```

## Verification and timing

The engine and feel suites include the existing launch, grip, drift, locking, shifting, impact and determinism thresholds. The added mechanics tests check the shared-rotor solve against a 250 N m steady input, output impulse and energy conservation. The material test integrates 40,000 independent bristle strips across the slipping and sticking regions with different axis stiffnesses. The garage checks exercise a limited torque curve, large-turbo launch, old packed specs, actual ceramic mass, heat capacity and proportional lining wear.

GCC 13 and Clang 18 each passed 211 engine, 19 feel and 641 tuning checks. The native mechanics, matter and crash checks passed under AddressSanitizer and UndefinedBehaviorSanitizer with GCC and Clang. The garage assembly, damage and in-memory arena checks passed.

On the mixed Room workload the GCC 13 single-core native times were 3.189, 3.169 and 3.131 s for six cars over 60 s. In interleaved runs on the same core, allowing GCC to emit out-of-line calls for the small matrix–vector product and point impulse took 3.355, 3.324 and 3.387 s. Inlining those two operations left every recorded state field bit-identical, across all six cars at each of 2,400 Room ticks. The garage, driver and telemetry take additional CPU time. Shared-host timings vary with other jobs. The compiler uses `-ffp-contract=off`, without FMA or fast math.
