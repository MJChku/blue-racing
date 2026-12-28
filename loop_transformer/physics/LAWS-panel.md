# Air on panels

`panel.hpp` gives the force of air on flat pieces, in SI units. It does not know what a piece belongs to. Everything follows from place, direction, size, roughness, openings and the velocity of the air against the piece.

## How to call it

| Function | Takes | Gives |
|---|---|---|
| `free_panel(p, air, density)` | a panel with air on both faces, velocity of the air against it | `AirLoad`: force N, moment N m about the centre of the panel |
| `skin_panel(p, air, density, inner, outer)` | a panel in a closed skin, pressure behind and outside it, Pa against the still air | force, moment, outer pressure |
| `panel_air(p, air, density, inner, outer, open)` | the same panel, `open` from 0 (shut) to 1 (air on both faces) | the blend of the two |
| `skin_pressure(slender, out, along, local)` (`hull.hpp`) | height over length, direction out of the skin, direction of the stream, local velocity for a stream of 1 m/s | pressure coefficient |
| `inner_pressure(openings, n)` | area and outer pressure of each opening into one volume | pressure in the volume |
| `passage(outlet, loss, out, air, density, inlet, outlet)` | a duct with its resistance in dynamic pressures | force from the change of momentum |
| `Channel::solve(gaps, n, p, wake)` | the gap under a shape, in pieces from front to back, with the speed that the shape alone gives there; the pressure where the gap opens | mean pressure coefficient under each piece |
| `Hull::build`, `Hull::stream` (`hull.hpp`) | the cells of one half of a closed shape | local velocity for a stream of 1 m/s along each axis, as a matrix |
| `Skin::build`, `read`, `push`, `tilt` (`hull.hpp`) | the same, with the regions that share each cell | force, moment and mean pressure of every region for every direction of the stream; the part of it on which the stream pushes; the flow in the gap below for each height of its ends |
| `vortex(panel, place)`, `circulation(panel, force, air, density)` | a loaded panel and a place near it | the velocity that its load causes there |

`air` is the velocity of the air minus the velocity of the panel at its own centre, with its own motion and turning. A panel that swings open is given its turned `out` and `ahead`, its own velocity and `open`.

## Laws

| Part | Law | Source and check |
|---|---|---|
| Velocity over a closed shape | A constant source on every cell of the skin, no flow through any of them, mirrored at the ground and at the middle plane. Near cells are averaged over 3 × 3 points. Cells that face back by 30 to 60 degrees are opened more and more, for the wake. | Hess and Smith, *Progress in Aeronautical Sciences* 8 (1967); solved by GMRES, Saad and Schultz (1986). At the side of a ball the stream is 1.5 times as fast, as exactly known, within .05. |
| Force on a region | The pressure is summed over all cells for 72 × 37 directions of the stream and kept as a table. A cell on a border belongs to each region by its share of the area. | See "Cells" below. |
| Pressure on the skin | c = 1 − (v/V)², tangential part of the local velocity. Where the skin falls away by more than 20 degrees it turns into the pressure of a wake, −.20. | Bernoulli. −.20 is a usual base pressure of blunt vehicles, an **estimate** here. |
| Rounded front edges | Nothing is added: the cells follow the curve. | The front half of a long round body has a drag below 2 % of its face; d'Alembert's result for an attached flow is 0. |
| Stream from the side | The whole shape as a low wing on its edge, lift slope (π/2) × height/length per radian. | Jones, NACA report 835 (1946). |
| Lifting plate or wing | Slope 2πA/(2+√(4+A²)), induced drag c²/(.9πA). Plates across the ends raise A by the factor 1+1.9 h/b. | Helmbold (1942); Hoerner, *Fluid-Dynamic Drag* (1965). |
| Leading edge | A round nose keeps its suction, so that the force stands square to the stream. A sharp edge loses it. | Thin wing theory. Between them linear in thickness/chord up to .08, an **estimate**. |
| Stall | From a section lift of .75 (sharp) to 1.3 (round) on, blended into a bluff plate, 1.11+.018 A when square to the stream. | Viterna and Corrigan, NASA CP-2230 (1982); Hoerner (1965). |
| Strip at the trailing edge | A flap of the same height that turns the flow with a third of its angle. | Glauert's thin flap; fitted to the trend in Liebeck, *Journal of Aircraft* 15 (1978). |
| Effect on the neighbours | Circulation = force/(density × speed × span), velocity by Biot and Savart, doubled at a wall. | Kutta and Joukowski; Prandtl. |
| Gap over moving ground | The shape has its own flow in the gap, solved at its real clearance (its ends at 2, 4, 8 and 16 cm in all combinations, cubic in the logarithm between them). The gap law works out what friction, side plates, lips and dead water change in it: friction .008 on the skin and on the ground, which moves with the stream; air at the sides has to be set moving across, with 2/3 of the half width as inertia; the outlet has the pressure of the wake. | Widnall and Barrows, *Journal of Fluid Mechanics* 41 (1970); Bernoulli and Darcy. A bare underside has .08, as Colebrook gives for 5 cm obstacles on one side. |
| Loaded wing above the outlet | The velocity of its vortex and of the image in the ground lowers the pressure at the outlet and draws air through the gap. | Biot and Savart, Bernoulli. |
| Entry under a sharp lip or edge | The stream narrows as under a gate, to .611 of the slot when it comes from everywhere; the speed of what enters at the sides goes into the vortex behind the edge. | von Mises, *Zeitschrift des VDI* 61 (1917). |
| Widening at the end | .85 of the ideal rise in pressure, less behind slow air. Fins only rub and shut the sides; a gain from their number is not known to the author, so there is none. The stream follows a widening whole up to 20 degrees and not at all beyond 40; the rest is dead water. Beyond a length of 4.4 throats these angles fall with the root of the length. | The root: Kline's line in Reneau, Johnston and Kline, *Journal of Basic Engineering* 89 (1967). The angles are **set by** the published body below, whose lift still grows at 20 degrees and no longer at 30. |
| Slow air before a widening | Its share of the gap grows with the friction of the wall up to √f/(1+√f), and takes 2.4 times that from the recovery, counted from the .08 of a smooth wall. | Momentum of a boundary layer; full profile as a power law, as in Greywall, NASA CR (1980). Measured on cones: 15 to 20 points of recovery less from a blockage of .03 to .12 (Dolan and Runstadler, NASA CR-2299, 1973). Used beyond .12, up to .22. |
| Edge of a cover beside bare metal | The gap changes at once: (v₁−v₂)² where it widens, half a dynamic pressure at most where it narrows. | Borda, *Mémoire sur l’écoulement des fluides* (1766): the loss at a sudden widening. |
| Openings | Flow through each opening goes with the root of the pressure difference; the inner pressure is where all of them cancel. | Orifice equation. |
| Hole in the skin | The part of the hole on which the stream pushes lets air in, which strikes what lies behind; the rest draws air out. What flows past rolls into the hollow, .025 of a dynamic pressure on the open area. | .025 is an **estimate** from cavity drag in Hoerner (1965). |

## Checks

**A published body** (Ahmed, SAE 840300) with a square back, 50 mm above moving ground, against [arXiv 2001.11074](https://arxiv.org/abs/2001.11074):

| Angle of the diffuser | 0° | 5° | 10° | 20° | 30° |
|---|---:|---:|---:|---:|---:|
| Lift coefficient, published | −.23 | −.57 | −.86 | −1.30 | −1.37 |
| This law, 45 × 27 cells on a half | −.31 | −.46 | −.60 | −.83 | −.78 |
| This law, 60 × 36 cells | −.29 | −.43 | −.57 | −.79 | −.74 |

The order is right and the size too small: from 10 degrees on the law gives a half to two thirds of the lift. The drag without a diffuser is .231 against .246.

**Cells.** `tools/check_air_grid.py` cuts the drawn skin into other grids. 250 km/h, mean of four shifted grids and the farthest of them from it:

| Cells, both halves | Side | Level at 58 mm: front N | Rear N | Drag N | On its springs: front N | Rear N |
|---:|---:|---:|---:|---:|---:|---:|
| 4,864 | 83 mm | 1,686 ± 54 | 4,960 ± 56 | 2,368 ± 11 | 2,616 ± 173 | 5,773 ± 143 |
| **9,720** | 59 mm | 1,634 ± 12 | 4,816 ± 22 | 2,362 ± 8 | 2,536 ± 77 | 5,440 ± 58 |
| 19,456 | 42 mm | 1,602 ± 8 | 4,750 ± 13 | 2,356 ± 5 | 2,497 ± 37 | 5,310 ± 28 |

Twice as many cells change front, rear and drag by −2.0, −1.4 and −.3 % at a fixed height, and by −1.5, −2.4 and −.3 % on the springs, which add what a changed height does. Half as many change them by +3.2, +3.0 and +.2 %, and by +3.2, +6.1 and +.4 %. So 9,720 is about the smallest number that will do.

**The gap** without losses has to give the flow about the whole body again (`tools/check_air_grid.py gap`). The sum below is within 2 % for clearances front/rear of 58/58, 30/30, 100/100, 50/80, 40/80 and 36/47 mm, and 11 % too small at 80/40. The peak right behind the front edge is too weak, by up to 29 % at 40/80 mm.

**Low gaps.** Losses and flow are worked out together, station by station, with Newton's method. What the flow has lost below the shape is missing at the outlet, where the pressure is that of the wake; so a large loss means less flow and less suction. Two faults were here before:

- The loss was cut off where the total pressure would have fallen below that of the wake. Behind a throat of 14 mm the air then ran at five times the speed of the stream for nothing.
- The flow solved for a gap of 2 cm was put on a plain gap that ran down to 4 mm behind a raised tail. That called for four times the speed of the stream out of both sides.

Load on the rear axle at 288 km/h, front at 60 mm, all in N:

| Rear at | 50 mm | 40 mm | 30 mm | 28 mm | 26 mm | 24 mm | 20 mm | 16 mm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| This law | 6,833 | 7,730 | 8,571 | 8,304 | 7,693 | 6,366 | 5,637 | 5,193 |
| Before | 6,833 | 7,730 | 8,510 | 8,769 | 9,138 | 9,606 | 21,062 | 36,995 |

The drop between 26 and 24 mm is the place where the last air stops running through to the outlet.

## Limits

- **The largest uncertainty: how much of the skin's detail the outer flow sees.** Seams, grilles and slots lie in slow air, so the skin is smoothed before it is cut into cells, with a standard deviation of 6 cm. That number is an **estimate**. Between 4.5 and 9 cm the front goes from −4 to +7 %, the rear from −4 to +9 % and the drag from +2 to −3 %, against 6 cm. This is more than any change of the cells makes.
- Nothing is calibrated on measurements of a complete shape. No published set with dimensions, clearance and forces was found for one like this.
- The pressure of a wake is the same behind every shape, so a tail that tapers gains nothing.
- Published diffuser bodies have their best clearance at 2.6 to 3.8 % of their length. Those have no side plates. With plates that nearly seal, this law has its best clearance at 25 to 30 mm.
- Below 2 cm the flow of the shape itself is that at 2 cm, and the plain gap to which it belongs is then 2 cm high as well, unless the underside itself is lower.
- The flow follows a change at once. The caller refreshes it every 0.38 m of air (4 ms at 95 m/s, at most 12 ms), and at once when the flow has changed by a quarter of a percent or the body has turned by a hundredth of a radian. A wing builds its load over some six chords (Wagner, 1925), 1.4 m for the smallest one here.
