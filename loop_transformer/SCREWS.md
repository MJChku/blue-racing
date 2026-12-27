# What the torque wrench changes

One driver on the dry Nordschleife, starting at 94 km/h. The correctly tightened car covered the first 1,000 m in 28.74 s. Each run changed just the named group. Left-front hardware is used where a corner is named. At 0% the screws are seated with no clamping force. At 150% the crew actually pulls the wrench, so a stretched or snapped screw stays that way.

Each cell gives **seconds lost / percentage of starting clamp lost on track**. A minus sign means a quicker run on this stretch. A dash means there was no initial clamp. **!** is a garage warning, **S** permanent stretch and **B** a broken or lost screw. **Stop** means the garage refused the start. A retired car shows the distance reached.

| Group (number × correct N·m) | Correct clamp / peak joint load (kN) | 100% | 70% | 40% | 10% | 0% | 150% |
|---|---|---|---|---|---|---|---|
| Wheel nuts (5 × 136) | 304.5 / 8.5 | 0 / 0.0 | 0 / 0.6! | 0 / 7.8! | +1.48 / 100.0! | +17.87 / –! | 0 / 0.0! |
| Hub bearing bolts (4 × 58) | 141.1 / 8.5 | 0 / 0.0 | 0 / 0.2! | +0.01 / 2.4! | +0.01 / 19.4! | +0.21 / –! | 0 / 0.0! |
| Toe link (1 × 132) | 69.1 / 8.3 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 5.2! | +0.01 / –! | 0 / 0.0!S |
| Lower link at upright (1 × 208) | 93.1 / 17.4 | 0 / 0.0 | 0 / 0.0! | 0 / 0.2! | +0.01 / 4.8! | +0.10 / –! | 0 / 0.0!S |
| Damper top (1 × 103) | 52.4 / 6.9 | 0 / 0.0 | 0 / 0.0! | 0 / 0.2! | 0 / 8.0! | 0 / –! | 0 / 0.0! |
| Anti-roll bar link (1 × 27) | 20.4 / 0.9 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 7.1! | 0 / –! | 0 / 0.0! |
| Caliper bolts (2 × 100) | 103.2 / 12.1 | 0 / 0.0 | 0 / 0.0! | 0 / 0.1! | 0 / 0.5! | 0 / –! | 0 / 0.0! |
| Disc bolts (10 × 29) | 219.5 / 23.8 | 0 / 0.0 | 0 / 0.0! | 0 / 0.8! | 0 / 3.4! | 0 / –! | 0 / 0.0! |
| Left front engine mount to tub (2 × 54) | 65.7 / 4.9 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.1! | 0 / –! | 0 / 0.0! |
| Cylinder head, left bank (10 × 112) | 529.9 / 59.0 | 0 / 0.0 | 0 / 0.0! | +0.01 / 0.0! | +0.58 / 0.0! | Stop | 0 / 0.0!S |
| Turbo flange (4 × 12) | 36.3 / 0.2 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.0! | 0 / –! | 0 / 0.0! |
| Splitter mounts (10 × 4.5) | 45.1 / 0.3 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.0! | 0 / –! | 0 / 0.0! |
| Rear wing to left post (2 × 27) | 40.9 / 0.7 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.1! | 0 / –! | 0 / 0.0! |
| Steering rack (4 × 54) | 131.4 / 16.6 | 0 / 0.0 | 0 / 0.1! | 0 / 4.2! | 0 / 100.0! | 0 / –! | 0 / 0.0! |
| Battery strap (2 × 18.6) | 28.2 / 0.0 | 0 / 0.0 | 0 / 0.0! | 0 / 0.0! | 0 / 0.0! | 0 / –! | 0 / 0.0! |

Clamp is the force pressing the selected faces together. Peak load is the largest force the whole joint carried in the reference run. Times are rounded to the nearest hundredth of a second. The short run measures immediate loosening. Fatigue can take many laps.

At 10% torque the five wheel nuts start to slide at 4.6 kN, against 45.7 kN at the correct torque. With the rack bolts seated by hand, the rack logged 534 mm of back-and-forth travel in total. A loose head leaks gas under load. The battery strap hardly affects the time here.

**Over a full lap.** The reference took 497.50 s. With the wheel nuts at 10% the car retired after 5.14 km. With the left cylinder head at 10% it finished 19.28 s later.

**Screws that nobody tightened.** Below half its clamp each row of screws is followed while the car drives, down to the last thread. engine/NOTES.md explains how. The table there lists what every kind of screw does over two laps at 10%.

**Limits of the simulation.** The turbo responds to whether its flange is attached, so it misses the exhaust leak from a loose flange. The disc bolts and anti-roll bar link can carry force or break, but play at those joints does not delay braking or roll resistance. A loose damper mount keeps the full spring rate and only takes up its clearance, at most 0.4 mm, so it costs no measurable time in this run. These cases should not be used to pick a torque.

At twice the specified torque, the 132 N·m toe-link bolt snapped before the wrench clicked. The garage refused the start.

Run `python3 loop_benchmark/screws.py --csv` for each garage message, installed sliding threshold, measured joint travel, turns backed out and clamp loss. Add `--long` to follow each car for a full lap from the same rolling start.
