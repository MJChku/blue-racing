# Side-by-side contact

Two standard assemblies, 1,540.79 kg each, ran on a flat surface at 40 m/s forward with the corresponding wheel spin. Each received half the prescribed lateral closing speed toward the other, starting 1 mm outside the first contact envelope. Longitudinal offsets were 0, 0.30, 1.40, 2.50 and 2.80 m. The second car ran straight. The first had a settled steering input of 0 or 0.05 rad. Each run lasted 450 ms. The laboratory offsets include wheels abreast, partly interlocked shoulders, an exposed wheel against a door and front-to-rear wheel encounters. The race replays below also include longitudinal overtaking speed.

## Forces and damage

Ranges span the ten geometries at the normal 0.5 ms step. A force is the peak summed normal force on that path. Peaks in different columns may occur at different times. The toe column gives the greatest absolute force in a single toe link across both cars. The capacity column compares each link's peak with its own compression capacity, then takes the maximum. This absolute-force ratio conservatively counts tension against the lower compression rating.

| Lateral closing (m/s) | Shell (kN) | Shoulder pair, max (kN) | Tyre–door, max (kN) | Rim pair, max (kN) | Toe (kN) | Max capacity used | Max link / rim set (mm) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.5 | 0–20.3 | 6.5 | 1.9 | 3.5 | 1.1–8.2 | 22% | 0 / 0 |
| 1 | 2.4–28.2 | 9.3 | 3.8 | 3.9 | 1.6–9.5 | 30% | 0 / 0 |
| 2 | 29.8–54.5 | 14.9 | 10.1 | 4.4 | 3.0–16.8 | 53% | 0 / 0 |
| 3 | 53.7–80.7 | 20.2 | 16.2 | 4.7 | 5.3–22.4 | 70% | 0 / 0 |
| 4 | 76.4–108.4 | 25.8 | 18.4 | 6.1 | 7.5–27.7 | 87% | 0 / 0 |

At 3 m/s with straight steering and 0.30 m stagger, peak link forces in catalogue order were 10.34, 12.13, 8.42, 4.43 and 19.88 kN. The shell took 71.32 kN, retained 19.81 mm of side crush and absorbed up to 706 J per car. With the wheel opposite the door at 1.40 m and 2 m/s, the door took 9.70 kN and the shell 53.26 kN. Opposing tyres never touched in that run. At 2–3 m/s the total normal force exceeded half its peak for 20.5–45 ms.

At 4 m/s and 0.30 m stagger the rear toe link approached buckling. At 0.5 ms it retained zero shortening. At 0.25 ms it reached its 31.96 kN compression capacity and shortened by 0.022 / 0.021 mm with straight / steered wheels. This is the only step-dependent damage classification in the grid. The greatest side crush at 4 m/s was 30.1 mm. No rim acquired a permanent dent in the grid. All 100 trials retained every link tube. In the incoming build, the same stagger at 3 m/s already shortened a toe link by 0.12 / 30.95 mm.

Reproduce with `CXX=g++ python3 loop_transformer/engine/check_engine.py --rubbing`. The CSV includes both step sizes, individual link families, pulse duration, permanent side crush, and maximum shell work per car. Active time counts all samples above 1 N and can include a sustained rub. [All 100 measurements](side_contacts.csv)

## Race replays

| Reproduction | Incoming engine | Corrected engine |
|---|---|---|
| Dry Balanced, seed 3, Ember and Ion at Flugplatz, 61 s | The largest displayed hit was 5.32 km/h. Ember's front-right tie ends saw 62.44 kN and slipped 2.89 / 2.60 mm. The rim and tube retained zero metal set. | The front-right end peaked at 6.16 kN. Both cars retained zero end slip, tube shortening and rim set. |
| Mixed passing run, launch station 18,719 m, Vega and Sora at Antoniusbuche, 22 s | The display reported 9.77 / 9.17 km/h. At wheel engagement the cars were also passing at 7.28 m/s longitudinally. Vega's rear-left tube shortened 45.71 mm. Sora's rear-right tie ends saw 57.23 kN and slipped 2.56 / 2.39 mm. Both tubes remained attached. | The same rear tie ends peaked at 22.31 / 25.11 kN. Neither slipped or shortened. Actual barrel engagement left 2.26 / 3.41 mm native rim dents. Both dents stayed below the model’s 4 mm puncture threshold. The largest displayed hits were 13.32 / 12.51 km/h. |

The race display takes the lesser of measured closing speed and accumulated impulse divided by one quarter of the car mass. It cannot reconstruct the two components of approach velocity from that single number. At the time of these replays the game did not hand native `rim_crush_m[4]` to the garage, so it returned no rim repair despite the native dents at Antoniusbuche. `arena.Car.settle()` passes it on now.

## Geometry and load paths

* The first body contact used to anchor the pressure point to the original pieces of skin. At Antoniusbuche the geometrical overlap reached 105 mm while the old stroke reached only 14 mm. Two sliding flanks now apply force at the current overlap's pressure centre, and incremental work follows the newly loaded zones. The force still integrates motion at the application point.
* The old skew-disc distance iteration could leave a normal tilted away from the true common normal. Wheel spin then entered the apparent closing speed. The solver now handles face supports and intersecting planes directly and finds the stationary distance for disjoint circular boundaries. The tests rotate both profiles independently and check the normal velocity against zero. Deeply intersecting medial discs have no unique nearest surface normal. Their resultant acts on the line through both centres so neither spin supplies normal work. Spin still produces tangential slip.
* The widest part of the rendered sidewall lies 45% of the way from the bead seat to the tread. That shoulder can press the opposite rubber or the finite door, which loads its hinge and striker group. Two running casings flex in series. Separate metal contact requires overlapping axial widths **and** radial interference of the barrel profiles. Newly reached rubber or metal starts unloaded. The normal force acts through the actual contact lever and the five-link solver shares the resulting upright force and moment. [Running gear](../parts/running.py), [door and beam](../parts/chassis.py), [drawn sections](../race/partmesh.js)

## Physical scale and uncertainty

| Part | Physical comparison for this installation |
|---|---|
| Toe tube | The Ø20 × 2 mm chromoly tube has area 113.10 mm² and second moment 4,637 mm⁴. Nominal yield / ultimate in pure tension are 79.2 / 96.1 kN from 700 / 850 MPa. With E = 205 GPa and pinned lengths of 484.4 / 529.2 mm, Euler gives 40.0 / 33.5 kN front / rear. Allowing for material yield and initial bow gives installed compression limits of 37.8 / 32.0 kN. |
| Rod ends | M12 class 12.9 has nominal yield 1,080 MPa. With a 22 mm wide eye and support spans of 50 / 48 mm, plastic pin bending starts near 31.9 / 33.6 kN. Pin bending can change toe before a tube tears. The installed double-shear group has an estimated ultimate of 134.8 kN. A supplier's destructive test of this actual rod end was unavailable. |
| Tyre and rim | Installed cold casing rates are 203 / 241 kN/m at 145 / 150 kPa gauge. At the 80 °C blanket temperature the pressure-dependent rates are about 242 / 287 kN/m front / rear. At 5 kN one casing gives about 21 / 17 mm. Two identical casings give twice that travel. The equivalent wheel web at 5.5 MN/m gives 0.91 mm at 5 kN. Both the use of the radial casing rate for local lateral loading and the web rate for barrel contact are estimates. |
| Door and sill | The 40 × 4 mm steel intrusion tube spans 1.0 m between mounting-group centres. Central elastic stiffness 48EI/L³ gives 0.730 MN/m, or 6.85 mm at 5 kN. First fibre yield of the isolated, simply supported tube is about 6.2 kN. The model uses the beam as local equivalent compliance in series with the tyre. It represents gross door/sill crush on the parallel shell path. Local beam folding, hinges and distributed skin strain are unresolved. |
| Upright | The forged 7075 carrier is nominally 70 × 360 × 120 mm, E = 71 GPa. The hub model includes stub bending, bearing-row tilt and carrier compliance. At a 0.254 m lever, a lateral 5 kN in the rail model gives 0.15 mm of travel from stub tilt, 0.47 mm from the bearing rows and 0.06–0.07 mm from carrier tilt. The two-barrel contact uses an equivalent web rate. Bearing preload and the reduced wheel-to-wheel bearing reaction remain sources of uncertainty. |
| Contact time | For two 1,541 kg masses and two side structures, the initial series stiffness is about 1.62 MN/m. A quarter period, π√(m_eff/k)/2, is 34 ms for m_eff = 770 kg. This gives the time scale of a full-width pulse. Offset, rotation, ground forces and multiple simultaneous contacts account for substantial variation. |

Section and pin calculations follow Budynas & Nisbett, *Shigley’s Mechanical Engineering Design* (columns and beam bending), and ISO 898-1 nominal property classes. Closest-feature geometry follows Ericson, *Real-Time Collision Detection*. Published principles and the installed dimensions support the scale estimates. There is no matched instrumented GT side-rub pulse, sidewall lateral indentation curve or door assembly test here. The shoulder approximation for skew axes, Coulomb coefficients (0.70 rubber/rubber, 0.52 rubber/paint, 0.22 metal/metal), and omission of individual spoke snags limit predictions for a particular contact. [Tube dimensions](../parts/geometry.py), [material properties](../parts/materials.py), [installed fasteners](../parts/threads.py)

## Hard-impact reference

We repeated all eleven speed/angle combinations from the hard rail table in NOTES.md against the incoming and corrected libraries with the same present-day assembly and controls. Each run gave exactly equal values across 381 outputs (joint peaks, slip and separation, rim depths, link shortening and fracture, and residual shell crush). The historical table predates this assembly. For example, the present 100 km/h, 25° case gives 88.96 / 77.19 kN front / rear hub peak in both libraries, and the 195 km/h, 25° case gives 145.60 / 87.63 kN in both. These comparisons use the approach and two-second post-contact observation in `test_struck_side`. The 56 km/h symmetric frontal acceptance test yielded 469 mm residual crush per car. The 10 m/s straight bumper check still gave 0.32 m contact height, 0.1 rad/s peak pitch on each car and zero subsequent road contacts.

GCC and Clang passed 211 engine checks and 19 feel checks each. The tuning suite passed 641 checks. The generic mechanics scenes, 58,082 matter checks and native regressions also passed under AddressSanitizer and UndefinedBehaviorSanitizer with both compilers. GCC used 2.989 s of one core for 60 s of six-car mixed physics.
