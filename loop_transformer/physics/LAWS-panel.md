# Air on panels

`panel.hpp` gives the force of air on flat pieces, in SI units. It does not know what a piece belongs to. Everything follows from place, direction, size, roughness, openings and the velocity of the air against the piece.

## How to call it

| Function | Takes | Gives |
|---|---|---|
| `free_panel(p, air, density)` | a panel with air on both faces, velocity of the air against it | `AirLoad`: force N, moment N m about the centre of the panel |
| `skin_panel(p, air, density, inner, outer)` | a panel in a closed skin, pressure behind and outside it, Pa against the still air | force, moment, outer pressure |
| `panel_air(p, air, density, inner, outer, open)` | the same panel, `open` from 0 (shut) to 1 (air on both faces) | the blend of the two |
| `skin_pressure(shape, out, along, local, whole)` | direction out of the skin, direction of the stream, local velocity for a stream of 1 m/s | pressure coefficient |
| `inner_pressure(openings, n)` | area and outer pressure of each opening into one volume | pressure in the volume |
| `passage(outlet, loss, out, air, density, inlet, outlet)` | a duct with its resistance in dynamic pressures | force from the change of momentum |
| `Channel::solve(gaps, n, p)` | the gap under a shape, in pieces from front to back | mean pressure coefficient under each piece |
| `Shape::build`, `Shape::on` | the panels of a closed shape | local velocity for a stream of 1 m/s along each axis, as a matrix |
| `vortex(panel, place)`, `circulation(panel, force, air, density)` | a loaded panel and a place near it | the velocity that its load causes there |

`air` is the velocity of the air minus the velocity of the panel at its own centre, with its own motion and turning. A panel that swings open is given its turned `out` and `ahead`, its own velocity and `open`.

## Laws

| Part | Law | Source and check |
|---|---|---|
| Velocity over a closed shape | Constant sources on tiles of .40 m, no flow through any of them, mirrored at the ground. Panels that face back by more than 45 degrees are left open for the wake. | Hess and Smith, *Progress in Aeronautical Sciences* 8 (1967). Tiles from .30 to .45 m give the same answer; smaller ones follow the steps between flat facets. |
| Pressure on the skin | c = 1 − (v/V)², tangential part of the local velocity. Where the skin falls away by more than 20 degrees it turns into the pressure of a wake, −.20. | Bernoulli. −.20 is a usual base pressure of blunt vehicles, an **estimate** here. |
| Rounded front edges | Flat facets cut off the suction of rounded edges. It is added so that the front half of the shape has no pressure drag. | d'Alembert's result for a half body with an attached flow. |
| Stream from the side | The whole shape as a low wing on its edge, lift slope (π/2) × height/length per radian. | Jones, NACA report 835 (1946). |
| Lifting plate or wing | Slope 2πA/(2+√(4+A²)), induced drag c²/(.9πA). Plates across the ends raise A by the factor 1+1.9 h/b. | Helmbold (1942); Hoerner, *Fluid-Dynamic Drag* (1965). |
| Leading edge | A round nose keeps its suction, so that the force stands square to the stream. A sharp edge loses it. | Thin wing theory. Between them linear in thickness/chord up to .08, an **estimate**. |
| Stall | From a section lift of .75 (sharp) to 1.3 (round) on, blended into a bluff plate, 1.11+.018 A when square to the stream. | Viterna and Corrigan, NASA CP-2230 (1982); Hoerner (1965). |
| Strip at the trailing edge | A flap of the same height that turns the flow with a third of its angle. | Glauert's thin flap; fitted to the trend in Liebeck, *Journal of Aircraft* 15 (1978). |
| Effect on the neighbours | Circulation = force/(density × speed × span), velocity by Biot and Savart, doubled at a wall. | Kutta and Joukowski; Prandtl. |
| Gap over moving ground | One-dimensional flow with friction .008, worked out from the pressure at the outlet. | Bernoulli and Darcy; .008 is a smooth wall on one side at a Reynolds number of about 10⁶, slightly rough. A bare underside has .08, as Colebrook gives for 5 cm obstacles on one side. |
| Entry under a sharp lip | The stream narrows as under a gate, from .61 of the gap to 1 when the gap takes only what flows towards it, and widens again with Borda's loss. | von Mises, *Zeitschrift des VDI* 61 (1917). |
| Widening at the end | Between fins most of the pressure comes back, .75 of it with three and .85 with five, less from 10 degrees on. | Order of size of plane diffusers, Reneau, Johnston and Kline (1967). An **estimate**. |
| Slow air before a widening | Its share of the gap grows with the friction of the wall up to √f/(1+√f), and takes 2.4 times that from the recovery, counted from the .08 of a smooth wall. | Momentum of a boundary layer; full profile as a power law, as in Greywall, NASA CR (1980). Measured on cones: 15 to 20 points of recovery less from a blockage of .03 to .12 (Dolan and Runstadler, NASA CR-2299, 1973). Used beyond .12, up to .22. |
| Edge of a cover beside bare metal | The gap changes at once: (v₁−v₂)² where it widens, half a dynamic pressure at most where it narrows. | Borda, *Mémoire sur l’écoulement des fluides* (1766): the loss at a sudden widening. |
| Air from the sides | An orifice, smaller the faster the stream runs along the slot (`GRAZE` = 1, **estimate**). It joins with the speed of the stream, so the gap loses 2 s v (v−1) of its pressure for a share s. | Balance of momentum. |
| Openings | Flow through each opening goes with the root of the pressure difference; the inner pressure is where all of them cancel. | Orifice equation. |
| Hole in the skin | What flows in strikes what lies behind with the outer pressure. What flows past rolls into the hollow, .025 of a dynamic pressure on the open area. | .025 is an **estimate** from cavity drag in Hoerner (1965). |

## Limits

- Nothing is calibrated on measurements of a complete shape. No published set with dimensions, clearance and forces was found for one like this.
- The pressure of the outer flow lies on the thin gap below the shape without a change. Vortices along its lower edges are missing, so the effect of low side plates is uncertain.
- Published diffuser bodies have their best clearance at 2.6 to 3.8 % of their length. This law has a flat best range at about 1.5 to 2 % with the tail 20 mm higher than the nose.
- The flow follows a change at once. The caller refreshes it every 4 ms, far quicker than a wing builds its load (Wagner, 1925).
