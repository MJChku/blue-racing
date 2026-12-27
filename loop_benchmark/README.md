# Local weights benchmark

Run these commands from this directory with the existing chat server running. The evaluators use Python 3 and the standard library. They send requests to 127.0.0.1 only and never update model files. Choose a new report filename each time.

## Translation

```sh
python3 -B translation.py --label next --out next-dev.json --compare live-translation.json
python3 -B translation.py --label next --split test --out next-test.json --compare live-translation-test.json
```

Each split contains 12 pairs tested independently in both directions. Every request starts a fresh conversation in the source language. The server receives only the instruction and the source sentence. The first item in each language column is the source. Vertical bars separate accepted answers in the target column.

Scoring ignores letter case, terminal sentence punctuation and spacing differences in Chinese. It keeps negation, quantities and word order. Check the raw answers marked `review` for valid alternatives. A match count measures agreement with the listed references. It is a small diagnostic, not a translation quality estimate. Use development items for inspection. Keep test items out of weight construction and rotate them before using them for new experiments.

## Other capabilities

```sh
python3 -B bench.py --label next --out next.json --compare live.json
python3 -B bench.py --label fresh --seed 91436 --count 10 --out fresh.json
```

Compare only identical suites. The comparison exits with status 1 on a lost pass and saves the changed row indices. Review lost passes before adopting a checkpoint. For new random cases, run the same seed and count on each checkpoint. Cases in one group may reuse a sentence frame, so count distinct skills separately from the number of trials.

The default run has 61 answer-required cases, four explicitly unbound lookups where the correct result is empty, and four unscored prompts for inspection. RTL tests cover single-bit expressions with a restricted truth-table interpreter. The command test checks text only. The image and video prompts exercise only the text endpoint. No generated commands, RTL or media are executed.

## Current runtime

The local model now reports `byte-lm-v1` and predicts UTF-8 bytes with a linear output projection. The historical comparisons below used the retired rule-based chat decoder. Each legacy output token could represent an entire word. Use model version and generation budget when comparing runs. The file `byte-lm-v1-12tokens.json` records the raw API responses on the same prompts with a 12-byte output budget.

## Historical Walsh v3 checkpoints

| Report | Answer-required passes | Unbound controls | Gains vs original | Losses vs original |
|---|---:|---:|---:|---:|
| original.json | 35/61 | 4/4 | — | — |
| slotmix.json | 40/61 | 4/4 | 10 | 5 |
| context.json | 41/61 | 4/4 | 6 | 0 |

The original weights are backed up as `*.prior-slotmix.safetensors`, the intermediate revision as `*.intermediate-slotmix.safetensors`. The final revision changes the byte embeddings, first layer attention and feed-forward projections, pointer threshold and lexical key matrix. It uses the preceding character boundary to reduce smoothing at the start of a line. Isolated misspelled lookup keys still fail. Four gains come from the same misspelled project-name question with different values. Two gains come from misspelled greetings.

Both final translation reports contain 0/12 matches per direction. All answers were empty. The retired chat decoder could copy input pieces, emit digits, or select one existing lexical item and punctuation. Neither the copy path nor the digit path can supply the missing target-language letters in this suite. Of the 48 cases, only the two Chinese greetings or courtesy expressions in development have an accepted answer in the existing 40-word output vocabulary. Neither succeeded. A new output path is required for general translation.

The server reports the same model ID and version string across numeric revisions. These SHA-256 prefixes identify the files for these runs.

| Checkpoint | Backbone | Head |
|---|---|---|
| Original | 94d78d5a90d77d28 | f546635d7852f3af |
| Intermediate | f80cbe75ba7b6b24 | a29955a7199f7139 |
| Final | fd74c36cde2fb38c | efa15c84ee8a0ef6 |

## Full-loop driver verification

Run these commands from loop_transformer after [setup](../README.md). Use a quiet Mac and stop the simulator before loading another model for offline tests. The 7B and 2B checkpoints compete for unified memory.

```sh
.venv/bin/python ../loop_benchmark/audit7.py
.venv/bin/python ../loop_benchmark/fast7.py
.venv/bin/python ../loop_benchmark/traffic.py
```

[audit7.json](audit7.json) records the ordered runtime calls for 28 distinct layer objects over two visits. The audit compares the saved gate to the donor's final normalization channels, checks all 3,584 entries, and zeroes the gate in memory for one counterfactual inference. On the test prompt the relative L2 change between inputs to layer zero was 0.1366 and the largest absolute change in an action logit was 0.0566. The diagnostic does not update checkpoint files.

[fast7.json](fast7.json) contains warmed, isolated strategy calls. The baseline [seven.json](seven.json) includes reading the instruction tokens every time and computing the whole vocabulary. Prefix reuse, a smaller head and revised instructions all changed. These are development results and should not be attributed solely to the new weights. The steering readout in [camera7.json](camera7.json) was tuned on those 24 views.

For a separate HTTP test, start Race.command, then run `.venv/bin/python ../loop_benchmark/live7.py .cache/calibration`. It uses a temporary practice team with its own saved events. [live7.json](live7.json) includes cold start, 12 subsequent images and four radio requests. [live7-pressure.json](live7-pressure.json) is an earlier run under severe memory pressure. It illustrates why the median is not a latency guarantee. Model decisions take effect before a complete reply arrives.

[traffic.json](traffic.json) pairs nine race starts over 9 km with and without the traffic forecast. Without it the player had one contact, with it none. Mean time was 236.9 s without and 236.7 s with it. The player left the road once in each set.

## Races

Two laps against five rivals, from [distance.py](distance.py). Times are the player's total in seconds, from a rolling start, in the standard car. `Stop` is a Balanced race with a tyre change.

| Mode | Dry, seed 1 | Dry, seed 2 | Dry, seed 3 | Rain, seed 1 |
|---|---:|---:|---:|---:|
| Push | 1002.9 | 998.5 | 999.3 | 1286.6 |
| Balanced | 1014.2 | 1012.5 | 1015.4 | 1316.2 |
| Protect tyres | 1074.8 | 1073.3 | 1078.0 | 1388.2 |
| Save fuel | 1116.0 | 1113.8 | 1115.1 | 1430.2 |
| Stop | 1094.1 | 1100.4 | 1094.2 | 1400.0 |
| Drift | 1190.5 | 1209.8 | 1184.0 | 1394.1 |
| Slow down | 1213.0 | 1211.8 | 1212.6 | 1531.7 |

The road has its measured width of 8.9 m on average, and the driver has human reactions. On the earlier 12 m road with a driver without delay, Push took 976 to 982 s in the dry and 1172 s in the rain.

The player finished all 28 races. In the dry 2 of 126 cars were lost, both rivals, and there were 2 spins. The cars left the road 70 times, the player 10 times. In the rain 6 of 42 cars were lost, all rivals. For the rates per lap in larger samples see [the notes](../loop_transformer/engine/NOTES.md#the-driver-as-a-person).

Fields of standard, track and qualifying builds (`--mixed`, Push and Balanced, seeds 1 to 3) lost 3 of 72 cars: two of 36 in the dry, after one contact between Quiddelbacher Höhe and Flugplatz, and one of 36 in changing weather. The player finished all twelve. [passes.py](passes.py) counts 123 passes and one contact for equal cars, and 130 passes, 9 contacts and 3 lost cars for mixed ones, over seeds 1 to 3. Eight of the nine contacts happen on two stretches, from Quiddelbacher Höhe to Flugplatz and at Kesselchen, where the tarmac is about 8.4 and 8.1 m wide and a fast car catches a slower one. On the 12 m road there were 141 passes and 7 contacts, and no car was lost.

[mechanic.py](mechanic.py) drives two laps alone with each build. The first 10 random garage builds and both fast ones finished in Push and Balanced, 24 runs in all. In Balanced none left the road. In Push eight of the twelve did, seven of them once at Breidscheid (8,070 m), where they run a little wide, and build 8 three times. The track build took 468.5 and 468.3 s in Push, the qualifying build 466.5 and 467.4 s. Their ideal flying laps are 450.0 and 446.5 s. [ideal.py](ideal.py) gives the standard car 478.1 s on a flying lap. The driver reaches 494.7 s in Push and 503.3 s in Balanced.

## Fixed two-pass online updates

The current 8081 implementation removes attention KV storage. Historical cached timings above and the old audit JSON predate the change. Run the tests below from loop_transformer. The offline replay uses an isolated temporary database and observes 48 chronological samples 20 m apart. It compares frozen predictions and online predictions on the same camera features. Direction is the sign of the closest curvature class. Only passed points can supply training targets.

```sh
.venv/bin/python -B -m unittest test_private_weights
NODE_PATH="$PWD/.cache/calibration/node_modules" node ../loop_benchmark/private_frames.mjs .cache/private_frames
.venv/bin/python ../loop_benchmark/private_driver.py .cache/private_frames
```

For the [live check](private_live.json), start the simulator and run `.venv/bin/python ../loop_benchmark/private_live.py .cache/private_frames`. The script creates a new test driver. The [offline replay](private_driver.json) measures direction accuracy and mean absolute curvature error in inverse metres. Its repeated samples are correlated and cover less than a kilometre of the course. The scripts never export private weights.
