# What the torque wrench changes

One driver on the dry Nordschleife, starting at 94 km/h. The correctly tightened car covered the first 1,000 m in 28.70 s. Each run changed just the named group. Left-front hardware is used where a corner is named. At 0% the screws are seated with no clamping force. At 150% the crew actually pulls the wrench, so a stretched or snapped screw stays that way.

Each cell gives **seconds lost / percentage of starting clamp lost on track**. A minus sign means a quicker run on this stretch. A dash means there was no initial clamp. **!** is a garage warning, **S** permanent stretch and **B** a broken or lost screw. **Stop** means the garage refused the start. A retired car shows the distance reached.

| Group (number × correct N·m) | Correct clamp / peak joint load (kN) | 100% | 70% | 40% | 10% | 0% | 150% |
|---|---|---|---|---|---|---|---|
| Wheel nuts (5 × 136) | 304.5 / 8.4 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.0! | +3.78 / –!B | 0 / 0.0! |
| Hub bearing bolts (4 × 58) | 141.1 / 8.4 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.0! | +0.01 / –! | 0 / 0.0!S |
| Toe link (1 × 132) | 69.1 / 7.9 | 0 / 0.0 | 0 / 0.0! | -0.01 / 0.0! | +0.07 / 59.0! | +0.03 / –! | 0 / 0.0!S |
| Lower link at upright (1 × 208) | 93.1 / 17.5 | 0 / 0.0 | 0 / 0.0! | 0 / 0.2! | +0.03 / 9.3! | +0.07 / –! | 0 / 0.0! |
| Damper top (1 × 103) | 52.4 / 6.9 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 1.9! | 0 / –! | 0 / 0.0!S |
| Anti-roll bar link (1 × 27) | 20.4 / 0.9 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 13.0! | 0 / –! | 0 / 0.0! |
| Caliper bolts (2 × 100) | 103.2 / 12.0 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.0! | 0 / –! | 0 / 0.0! |
| Disc bolts (10 × 29) | 219.5 / 23.6 | 0 / 0.0 | 0 / 0.0! | 0 / 2.2! | 0 / 5.1! | 0 / –! | 0 / 0.0! |
| Left front engine mount to tub (2 × 54) | 65.7 / 4.8 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.0! | 0 / –! | 0 / 0.0! |
| Cylinder head, left bank (10 × 112) | 529.9 / 58.9 | 0 / 0.0 | 0 / 0.0! | +0.01 / 0.0! | +0.61 / 0.0! | Stop | 0 / 0.0!SB |
| Turbo flange (4 × 12) | 36.3 / 0.2 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.0! | 0 / –! | 0 / 0.0! |
| Splitter mounts (10 × 4.5) | 45.1 / 0.0 | 0 / 2.0 | 0 / 2.9! | 0 / 5.1! | 0 / 9.8! | +0.01 / –! | 0 / 1.4! |
| Rear wing to left post (2 × 27) | 40.9 / 0.0 | 0 / 0.5 | 0 / 0.7! | 0 / 1.2! | 0 / 2.7! | 0 / –! | 0 / 0.3! |
| Steering rack (4 × 54) | 131.4 / 15.7 | 0 / 0.0 | 0 / 0.0! | +0.01 / 0.0! | 0 / 0.0! | 0 / –! | 0 / 0.0! |
| Battery strap (2 × 18.6) | 28.2 / 0.0 | 0 / 0.8 | 0 / 1.1! | 0 / 2.0! | 0 / 4.8! | 0 / –! | 0 / 0.5! |

Clamp is the force pressing the selected faces together. Peak load is the largest force the whole joint carried in the reference run. Times are rounded to the nearest hundredth of a second. The short run measures immediate loosening. Fatigue can take many laps.

At 10% torque the five wheel nuts start to slide at 4.5 kN, against 45.5 kN at the correct torque. With the rack bolts seated by hand, the rack logged 528 mm of back-and-forth travel in total. A loose head leaks gas under load. The battery strap hardly affects the time here.

**Over a full lap.** The reference took 496.92 s. With the wheel nuts at 10% the car finished 0.64 s earlier, at 5% it retired after 5.14 km. With the left cylinder head at 10% it finished 19.75 s later.

**Play without a loss.** A nut that is still on its thread leaves its joint only the clearance of the hole, at most .4 mm. Gas blows out of a turbo flange that is only seated by hand, and the wastegate makes up for it. The disc slaps against its bolts when the brakes come on, the anti-roll bar acts only after its play, and the eye of a damper floats while the force changes sign. All this costs hundredths of a second. It gets serious once the nut is gone.

At twice the specified torque, the 132 N·m toe-link bolt snapped before the wrench clicked. The garage refused the start.

Run `python3 loop_benchmark/screws.py --csv` for each garage message, installed sliding threshold, measured joint travel, turns backed out and clamp loss. Add `--long` to follow each car for a full lap from the same rolling start.
