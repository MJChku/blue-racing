# Local loop transformer experiments on Apple Silicon

## Slipstream · Nordschleife

Run [Race.command](Race.command) in Finder. Keep its Terminal open. Visit [the race](http://127.0.0.1:8081/) and open **Race room**. Choose **Start practice** to race five simulated opponents. Choose **Create room** for a shared two-lap race. Enter the six-character room code from another client using **Join room** before the host selects **Start race**. Practice can pause. Leaving a live race retires the team. The server runs locally on IPv4 loopback. It has no public deployment, accounts or anti-cheat layer. Use separate browser profiles for distinct drivers. Keep each camera tab active. Rooms are in memory and are lost when the server stops.

Team radio accepts free text and quick messages. Try “Save gasoline please”, “Slow down”, “Tyre report”, or “Stress check”. Expand **Driver inputs & steering** to inspect the road crop, line adjustment and last strategy prediction. Race room → Driver memory shows saved messages, results and incidents. The journal lives in .cache/race-history.sqlite3 and the browser stores the random profile identifier. Removing browser data breaks the link to that history. The agent can read recent notes. The built-in driver retrieves up to three old notes for questions and backs off 7% in sections where it previously had an incident. The journal preserves exact events. Separately, the built-in driver updates two private matrices as it drives.

### Current built-in driver

The [live architecture](http://127.0.0.1:8081/driver) reports the models for each role. The old 2B label in the browser describes the vision tower and text generation. Steering and strategy now run on the [7B checkpoint](loop7.py). The simulator still assists line tracking, speed and overtaking.

* The original Qwen2.5-7B-Instruct 4-bit backbone is reused. Conversion saves 28 shared layers, a new diagonal recurrent gate derived from the last RMS normalization weights, and a six-row action head extracted from the language projection. No optimizer, fine-tuning, or memorized response cache. The 7B model visits the complete stack twice for every camera and strategy decision.
* The Qwen3.5 visual encoder runs twice. [Camera processing](camera7.py) pools the road region into eight tokens and zero-extends the channels for the 7B stack. The calibrated cosine readout combines 75% visual features with 25% 7B hidden features. These coefficients were selected on the development views. There is no learned alignment between the two checkpoints.
* [Private online weights](private_weights.py) are fixed in size and different for each driver. Pass one produces a 128-dimensional summary. A 128 × 128 transition matrix predicts the next summary, and the prediction feeds pass two. A 5 × 128 readout corrects bend logits. After the next observation the transition weights receive a bounded delta update. The readout learns from the actual simulated bend 26 metres ahead of an earlier frame, only after the car passes that point. This is supervised by past simulator geometry. No raw frames, text or transformer keys or values are saved in those matrices.
* Each profile stores 68,096 bytes of float32 parameters plus metadata in .cache/driver-weights.sqlite3. The database has owner-only file permissions. Keep this directory private. Anyone with the profile identifier can access that driver on this local prototype. The shared backbones stay frozen. Each in-flight session retains at most eight small delayed examples in memory, and the server limits that list to 32 sessions. A restart discards these examples and preserves the committed weights. External drivers manage their own learning.
* The live port 8081 driver, chat and radio run without attention KV caches. They still compute attention within each forward pass. The 7B strategy stack processes the whole instruction on every decision. The 2B generator recomputes its active text with each token, which increases response latency. The historical 8080 server and cached comparison scripts are separate. Private vision weights do not expand the 2,048-token active text window. Longer supplied histories still use lossy chunk selection.
* [Traffic prediction](driver_policy.py) forecasts 1.3 seconds on private copies of the simulation and tests pace reductions for impending incidents. This is a separate safety rule using privileged simulation state. It only modifies built-in driver pace. [Traffic tests](../loop_benchmark/traffic.py) use fixed strategy, five simulated rivals and neutral camera curvature to isolate the controller. They do not establish collision-free racing.
* [Radio conditioning](radio_model.py) uses model scores to select telemetry. Orders can carry a warning on high workload, fuel shortage or poor tyre projection. Current readings and historical events are separated. Generated reports can still make mistakes.

For the 7B build, install both donors and run the commands in the [repository setup](../README.md). For historical timing before the cache removal, compare [baseline](../loop_benchmark/seven.json), [optimized strategy](../loop_benchmark/fast7.json), [camera](../loop_benchmark/camera7.json) and [HTTP](../loop_benchmark/live7.json) measurements. They are development checks on one Mac. Separate warm-only timing from initialization, waiting behind other calls, and generating text.

### Earlier 2B driver and shared modules

The [browser](race/race.js) posts 320 × 192 road crops to /drive. The [vision encoder](camera_encoder.py) repeats all 24 vision blocks twice and emits 60 image tokens. [FullLoop](full_loop.py) visits all 24 language blocks twice. Both stacks reuse their respective weights. Each second pass receives the stack input plus the normalized first output scaled by 0.12 times input RMS per token. Each text pass has independent state. The live version is qwen35-vision2-language2-v2, converted without recurrent training from mlx-community/Qwen3.5-2B-4bit revision 674aaa7240b91e8012fcad5d791b7dfe5ba90207 under weights/qwen35-2b. Install requirements.txt in .venv on Apple Silicon. Inference uses MLX Metal.

- [Road readout](road_head.py) uses a cosine projection on vision features and language image states. Five steering classes use 20 calibration renders of constant-curvature roads. The readout sees no track position. Its estimate changes the target line and caps speed through bends.
- [Radio inference](race_server.py) scores the same text whether typed or selected. It subtracts a neutral baseline and holds the mode for reports or scores below one third. Replies use strategy or telemetry. Generated claims can be wrong. The line below each reply shows computed telemetry at receipt.
- The [race engine](arena.py) owns the clock, rankings, steering assistance, traffic avoidance, tyre wear and fuel. [vehicle.py](vehicle.py) holds the four-tyre dynamics, collisions and damage. The built-in driver uses course-aware assists for line tracking, safe speed and passing. Stress is simulated workload. The [course](race/nordschleife.json) is derived from [OpenStreetMap contributors, ODbL 1.0](https://www.openstreetmap.org/copyright), resampled to the [official 20.832 km](https://nuerburgring.de/info/nuerburgring/records?locale=en). The plan view follows the circuit. Elevation comes from public terrain data smoothed over about 70 m, so short bumps and corner banking are missing. The spectator view is generated in the browser by [view.js](race/view.js). The driver still sees the original [scene.js](race/scene.js) images because its steering readout was calibrated on them.
- [Local chat](http://127.0.0.1:8081/v1) uses loop-qwen35-2b. The 8080 server is a separate earlier experiment. A [lossy selector](long_memory.py) accepts at most 1,048,576 content tokens in a 32 MiB request. It chooses recent chunks and keyword matches before inference. The active model window including output is 2,048 tokens. Usage counts active prompt tokens. In the earlier cached experiment, KV across both passes was 4,992 bytes per active token including 3-bit values and affine metadata. That experiment used 39,075,840 bytes of fixed state. A synthetic 1,000,013-token request kept 1,429 tokens with 7,133,568 bytes of KV. This excludes weights, tokenizer memory and temporary buffers.

### Bring an agent

Select **Bring my own agent** before choosing Practice, Create room or Join room. Copy your private driver key. Each new session has a new key. The room code can be shared with competitors. Keep the driver key private. [agent_client.py](agent_client.py) contains a Python adapter and a simple transport test. Running it prompts for your driver key. To supply your own policy, import the adapter as shown below.

```python
from getpass import getpass
from agent_client import drive
from my_driver import policy

drive(policy, getpass("Private driver key: "))
```

The policy receives a dictionary containing JPEG bytes in jpeg, car telemetry, grid, clock, recent memory and new_messages. Return a dictionary for each action. A policy can send a reply string with either control style.

| Control style | Fields |
| --- | --- |
| Assisted | mode is Balanced, Push, Save fuel, Slow down or Protect tyres. line is lateral metres from −4 to +4, positive right. pace scales speed from 0 to 1.08. |
| Direct | controls is an object with steer in radians from −0.35 to +0.35, throttle and brake from 0 to 1. Reissue within one second or braking starts. |

Crashes have lasting effects. `car` reports `body` (four crushed corners from 0 to 1), `suspension`, `engine`, `impact` in m/s, `temps` and `loads` per tyre, `offroad` wheels and `wrecked`. A barrier or car impact with a closing speed of 47 km/h or more ends the race. Lighter impacts reduce grip, power and downforce and pull the steering to one side.

The wire protocol is JSON POST /arena with key and op. An observe request returns the JPEG in image as base64 and the last 30 messages with sequence numbers. Send action with the control fields at the top level. The manager tab supplies frames. In practice a stale agent freezes simulation after three seconds. In shared races a stale agent slows to a stop while others continue. The server advances on client requests, so at least one client must keep polling. There is no remote matchmaking service.

### Reproduce the driving checks

Run from this directory. Node is only needed to regenerate calibration frames. These reproduce the earlier 2B comparison. Use the root setup for the live 7B model.

```sh
npm install --prefix /tmp/loop-race @napi-rs/canvas@1.2.1
NODE_PATH=/tmp/loop-race/node_modules node ../loop_benchmark/camera.mjs /tmp/loop-race
.venv/bin/python road_head.py /tmp/loop-race
.venv/bin/python ../loop_benchmark/driver.py /tmp/loop-race
.venv/bin/python check_arena.py
.venv/bin/python ../loop_benchmark/million.py
```

[Paired results](../loop_benchmark/driver.json) use 19 development messages and 24 centered views of this circuit, scored for direction at 26 m. Both pass counts got 18/19 messages. The single-pass version got 17/24 views and two passes got 19/24. Two passes missed “Back off”. These checks cover only this simulator. [Translation results](../loop_benchmark/full-loop.json) also show mixed effects. Two passes scored 20/24 versus 19/24 on development and 16/24 versus 18/24 on the held-out set.

## Earlier chat server on port 8080

The default chat model is `loop-qwen25-6.68b`. This text-only decoder runs a local 4-bit checkpoint on Metal. Its 6,683,385,344 distinct parameters come from a weight transfer from Qwen2.5-7B-Instruct, including its tokenizer, embedding table and language head. Four pairs of neighboring blocks share weights, giving 28 transformer steps over 24 physical blocks. Each visit has a separate KV cache. The service context limit is 2,048 subword tokens.

The [converter](transfer_qwen_loop.py) blends 87.5% of the first block with 12.5% of the second for each pair, requantizes the projections, verifies all saved tensors, and records the donor revision and schedule in [the checkpoint manifest](weights/qwen25-loop/loop.json). The source model was already instruction-tuned. This transfer used no additional training. Install the `tokenizers` dependency in the project environment to run the transferred model.

1. If the server is stopped, open [Serve.command](Serve.command) in Finder. Leave that Terminal window open. Ctrl-C in the server window stops it.
2. Visit [the browser chat](http://127.0.0.1:8080/v1) or open [Chat.command](Chat.command) in a second window. In the browser, use New chat to clear the conversation. Refreshing also clears the page. It streams each reply. Enter `/new` to clear that client's history or `/quit` to leave.
3. For another client, use base URL `http://127.0.0.1:8080/v1` and model `loop-qwen25-6.68b`. Use `local` as a dummy key if required. Never supply an actual credential.

[serve.py](serve.py) implements a text-only subset of [Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create). It listens on IPv4 loopback, handles one request at a time and does not require authentication. Local programs can access the endpoint. Browser requests must come from the same local origin. Use `GET /v1/models` for discovery and `POST /v1/chat/completions` for requests. The client sends the whole message list on every turn. Each request starts with an empty cache. Neither program writes the transcript to a file.

```sh
curl -N http://127.0.0.1:8080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"loop-qwen25-6.68b","messages":[{"role":"user","content":"Hello"}],"stream":true,"max_tokens":16}'
```

Supported options include `stream`, `stream_options.include_usage`, `temperature` (default 0), `seed` and either `max_tokens` or `max_completion_tokens` (default up to 160 tokens). The 2,048-token context includes role labels, message text and requested output. End with a user message. Unsupported options return an error. There is no Responses endpoint or tool calling. Run `.venv/bin/python serve.py --size small` instead of the default launcher to serve `loop-small-untrained`.

### Earlier byte-level experiment

Use `.venv/bin/python serve.py --size 7b --port 8082` to run the earlier byte-level experiment separately.

The model encodes role headers and text as UTF-8 bytes. Each step runs the shared causal transformer twice and projects its final hidden state onto 256 byte logits and one end-of-sequence logit. Greedy decoding selects the largest logit at temperature zero. The server decodes generated bytes as UTF-8, displaying a replacement character for malformed sequences. The output projection uses a reproducible random initialization. The existing 2-bit backbone and its embedding table are loaded from the local checkpoint.

See [the inference code](chat_model.py) and [output weight initialization](build_lm_head.py). The older Walsh v3 benchmark reports measured a decoder that contained explicit rules and describe a retired implementation.

## Run the untrained video transformer

Double-click [Compose.command](Compose.command) and enter a prompt and a duration from 1 to 60 seconds. It runs the 7B model with two passes. [Direct.command](Direct.command) also lets you select small, 3b or 7b. Both use [direct.py](direct.py) and save a video, first frame and token report in a new directory under `outputs/`. No training, downloaded model, reference media, scene rules or color lookup is used by either launcher.

**Expect abstract patterns.** The transformer receives the spelling of each word. Its weights have no established mapping from those spellings to visual concepts. It has failed to depict recognizable subjects including a spinning pencil on a table. The weights are generated locally with deterministic mathematical formulas and a pseudo-random mixer. No one assigned billions of individual values by hand.

[The tokenizer](tokenizer.py) separates Unicode word runs, whitespace runs and individual punctuation or symbols. Runs longer than 16 UTF-8 bytes are split at code point boundaries. Up to 2,048 pieces are accepted, including spaces. Longer prompts are rejected explicitly. Joining `tokens` from `report.json` reconstructs the exact input. Each token vector joins position-specific byte embeddings with zeros for padding and a length correction. There is no unknown token or accepted word list.

```sh
.venv/bin/python direct.py 'a pencil spin on the table' --size 7b --seconds 7 --out outputs/trial
.venv/bin/python -m unittest discover
```

The model predicts four temporal slices. The duration changes interpolation and playback length. There is no additional motion planning for a longer clip. [Model details](#direct-text-to-video-experiment) appear below.

## Legacy scripted illustrations

The following examples come from a separate, rule-based renderer. To reproduce them, use `.venv/bin/python compose.py "your description" --seconds 8 --out outputs/illustration` from this directory. Run `.venv/bin/python compose.py --vocab` to inspect its limited vocabulary. The old [Generate.command](Generate.command) still runs a separate scripted landscape experiment.

### Try animal combinations

> A fox with rabbit ears and zebra stripes runs right on the beach at sunset with three birds.

> A luma is a fox with rabbit ears and zebra stripes. A luma runs right on the beach at sunset with three birds.

These two prompts produced [the same six-second movie](luma/video.mp4) at seed 42. The name “luma” exists only for the duration of the second prompt. [Inspect the source of each trait](luma/report.json) under `plan.items[0].source`. A donor can supply ears, tail, antlers, mane, coat, markings, legs, neck, snout, size or gait. Try a spotted rabbit, a blue pony, or a deer with a fox tail. The animal animations support walking, running, hopping and standing. The “then” action sequence is for human figures.

[inheritance.py](inheritance.py) uses a hand-authored hierarchy and sparse overrides for 25 animal labels. Each of 15 attributes starts at the requested species or its donor. Fixed attention follows the parent link until that attribute has a value. The [shared renderer](quadruped.py) receives proportions, colors, part choices and movement settings. The geometry and motion are hand-coded. Family membership and the traits of the families themselves are supplied facts. A completely unfamiliar name requires a description.

Run `.venv/bin/python evaluate_inheritance.py` for the [consistency check](audit/inheritance.json). Four passes filled all 375 slots from 80 directly specified species entries and their ancestor facts. Across 6,600 donor and target combinations the results matched a separate traversal of the same authored hierarchy. Only 4,248 combinations changed any value, since many species share traits. These counts measure rule execution, not recognition of unknown animals or visual quality.

## Define an unfamiliar object in text

Supply the complete prompt as one argument to `compose.py`. A definition gives a name to a composition of parts. The last sentence describes the scene. The name is local to that prompt. No file, example image or retraining is needed.

> A flaro is a gold star inside a teal circle. Two flaros spin above a boat on a lake.

[Watch the result](invented/video.mp4). For nested definitions, try the following examples.

> A hub is a gold circle inside a midnightblue circle. An axle is a hub left of a hub. A cab is a skyblue rectangle inside a crimson rectangle. A rover is a cab above a firebrick bar above an axle. A rover moves right on the ground in a desert at dawn.

[Watch the rover](rover/video.mp4).

> A port is a navy circle inside a turquoise circle. A cabin is a port inside an ivory square. A flame is an inverted gold triangle inside an inverted orange triangle. A rocket is a crimson triangle above a cabin above a crimson bar above a small flame. Two rockets rise over mountains at night.

[Watch the launch](liftoff/video.mp4).

- Use a single new English word as a name. Add “s” for the plural. Parts can refer to earlier names. Cycles are unsupported.
- Parts include circle, oval, square, rectangle, triangle, trapezoid, diamond, star, bar, ring, semicircle, heart and crescent. Colors can be CSS names or six-digit hex codes. Modifiers include small, tiny, large and inverted.
- Join parts with “above”, “below”, “left of”, “right of” and “inside”. Say “move left”, “move right”, “rise”, “fall”, “spin” or “bounce” for custom objects. Use “on the ground” to anchor the base.
- Use numerals or one through twelve, up to 24 instances in total. Large groups can overlap. The grammar limits definitions to 16 terms, 64 expanded parts per name and 384 expanded custom parts per scene.
- People can perform a sequence with “then”. Try [walking, stopping and waving](sequence-example/video.mp4). Each action gets the same duration and the pose interpolates at boundaries.

The [parser](definitions.py) handles a restricted grammar. The [four-head recurrent network](spatial.py) uses 68 hand-set scalar entries and operates on parsed relations. The [timeline](timeline.py) and GPU renderer animate the result. Without an explicit definition, an unfamiliar object name carries no visual information. The model cannot infer that name’s appearance from general knowledge. Check a prompt with `compose.py --plan` before generation. Omitted words are flagged.

### Reproduce the checks

```sh
.venv/bin/python -m unittest discover
.venv/bin/python evaluate_spatial.py
.venv/bin/python verify_motion.py
.venv/bin/python audit.py
```

In the [spatial experiment](audit/spatial.json), each of 20 trials per size permutes node indices along a linear chain with one ordering direction. At 24 nodes one pass resolved 900 of 5,520 ordered pairs and 23 passes resolved all 5,520. This tests graph propagation on known relations. It cannot establish visual comprehension. [Decoded motion](audit/motion.json) measures actual displacement of colored components across the saved MP4 frames.

The [original](audit/before.json) and [updated](audit/report.json) comparisons isolate geometry from tint. Count and ordering now affect frames. Unfamiliar named subjects, verbs and locations still give identical geometry in the three failing comparisons. Differences in RGB alone do not establish a match.

## Illustrated scenes

The legacy `compose.py` accepts 1–60 seconds at 720p and 24 fps. The older small, 3b and 7b stacks remain optional CLI experiments for background tint. See [the beach example](shore/video.mp4) and [the waving example](meadow/video.mp4).

```sh
.venv/bin/python compose.py --vocab
.venv/bin/python compose.py "a beautiful girl on the beach" --seconds 8 --out outputs/shore
.venv/bin/python compose.py "a woman in a red dress waving in a meadow with pine trees and birds at dawn" --seconds 4 --out outputs/fields
.venv/bin/python test_compose.py
```

[concepts.py](concepts.py) maps built-in words and definitions from the current prompt to a plan. The decoder uses an adult figure for “woman” and “girl”. An unqualified beach scene defaults to sunset. Subjective terms such as “beautiful” have no representation. Check the `unmapped` list in each report. It lists unrecognized content words, but a recognized word is no guarantee that its relation to the other words was interpreted correctly. Negation, age, fine-grained identity and interactions are unsupported.

[figure.py](figure.py) computes joint positions for standing, walking, running and waving. [implicit.py](implicit.py) converts the lower and upper profiles of body parts and props to ReLU coefficients by taking successive changes in segment slope. [implicit.metal](implicit.metal) evaluates these functions per pixel and composites them over the procedural terrain, lighting and water. Only when selected on the command line, the untrained loop transformer in [direct.py](direct.py) contributes a bounded background tint. The visual meaning is supplied by the hand-authored geometry, lexical associations and movement rules. The tests check this by zeroing out the transformer contribution, removing the figure and changing clothing colors separately. New composite shapes can be defined in a prompt. The primitive shapes and motion rules are hand-authored.

## Earlier hand-set landscape transformer


The entire checkpoint is built by `build_weights()` in [loop.py](loop.py). There is no optimizer, training data, remote API, pretrained checkpoint or fine-tuning step. Inference uses MLX and Metal on the GPU. Python handles tokenization and verse composition. FFmpeg encodes the MP4 locally. The Apple Neural Engine is not used.

## Text to video

Double-click **Generate.command** in Finder. Type a landscape or cartoon description, then enter a duration in seconds. The movie opens automatically in the default player. Output goes to a timestamped folder under `outputs/`. No input image is required. For example, try “Cartoon fox pilot in a balloon above snowy mountains at sunrise” or “A lake reflecting the aurora at night”.

## Run on this Mac

From this directory, using the installed environment, run any of these commands. Set a new output folder to retain earlier results.

```sh
.venv/bin/python run.py --seconds 60 --out flight
.venv/bin/python run.py "Aurora over a snowy mountain lake, night" --out north
.venv/bin/python run.py "Ringed planet above desert dunes, violet sky" --mode image --height 1080 --out dunes
.venv/bin/python run.py "Rolling green hills at dawn" --mode text --out poem
.venv/bin/python run.py --vocab
.venv/bin/python test_loop.py
.venv/bin/python benchmark.py
```

Use `--seed` to vary terrain and language, `--loops 1` to suppress inferred associations, and `--rebuild` to regenerate the weight file after editing the vocabulary or connections. The default is four loops. The run log includes recognized words and the selected concepts after each pass. The `all` mode writes a short poem, a PNG, a silent MP4 and a JSON record. The PNG is the first frame before video compression. For a fresh installation on this platform use Python 3.12, create a virtual environment and install [requirements.txt](requirements.txt).

## Capabilities and boundaries

The model maps words to 14 attributes through cross-attention. A shared self-attention and ReLU block repeatedly propagates evidence between attributes. For example, “aurora” selects the sky on the first pass, suggests night on the second and the moon on the third. An explicit hour takes priority. The model has 34,545 stored FP32 values, including zeros and identity entries, in [handset.safetensors](handset.safetensors). File size is 138,924 bytes. These counts exclude the program and renderer.

The outputs are a hybrid of attention and hand-written decoders. Scene words combine across attributes. Unknown terms are ignored, and an entirely unknown prompt raises an error. Negation, arbitrary objects, and complex spatial relationships are unsupported. The visual decoder uses a continuous 3D height field with lighting and reflections for painted landscapes. The cartoon decoder uses layered scenery, birds and an optional balloon with an animated fox. Camera controls vary by style. The cartoon is one continuous shot. It has no audio or scripted plot. The detailed landscape renderer is slower. Pixel content comes from those programs, not from a learned visual distribution.

The language decoder composes short scene verse with a hand-written grammar. For a separate open-vocabulary continuation experiment, supply your own UTF-8 file and a prefix occurring in it.

```sh
.venv/bin/python run.py "The pilot" --mode text --source demo/text.txt --tokens 16 --out continuation
```

This mode uses recency-weighted attention over eight-word windows in the supplied text and copies a possible next token. It can reproduce passages verbatim. It creates no persistent memory and cannot answer general questions about the text. Neither language path provides general chat or long-context reasoning.

## Measurements on this M1 Pro

| Local run | Result |
|---|---|
| [Cartoon](demo/video.mp4) | 1,440 frames, 1280 × 720 at 24 fps. Render and encode took 9.46 s, 11.49 s including model initialization and decoding for verification. |
| [Aurora](aurora/video.mp4) | 120 frames, 1280 × 720 at 24 fps. Render and encode took 5.74 s. |
| [Prompt benchmark](benchmark.json) | 8,192 / 32,768 / 131,072 recognized words took 3.02 / 8.48 / 32.46 ms in a median of three warm runs. |

The input test repeats “snow” followed by a single “balloon” and checks that the last concept reaches the cartoon style slot. Its fixed query count makes this linear in input length. These timings measure neither language comprehension nor autoregressive generation. MLX peak bytes omit other process memory. Runtime varies with system load.

## Planning a larger model

Metal reports 16 GiB unified memory and an approximately 11.84 GiB recommended GPU working set. The latter is a guide, shared with other activity. For comparison, a hypothetical 4-bit decoder with one FP16 scale and bias per 64 weights uses 0.5625 bytes per weight. At 3B, 7B and 14B unique weights that is about 1.57, 3.67 and 7.33 GiB before temporary buffers, cache, unquantized layers, and graphics. A 3–7B design is a practical starting budget. The 2-bit experiments below use a different storage format.

A conventional autoregressive model with independent key and value caches for each layer visit uses approximately

```text
cache bytes = 2 × batch × tokens × layer visits × KV heads × head dimension × bytes per element
```

At batch one, 24 visits, eight KV heads, head size 128 and FP16 cache entries, 8,192 tokens take 0.75 GiB, 32,768 take 3 GiB, and 65,536 take 6 GiB. Repeating all 24 layers twice with separate caches doubles these figures while reusing the weight storage. Cache sharing, grouped-query attention, quantization or windowing can change this. The tiny scene model has no autoregressive KV cache. Adding more hand-set parameters alone cannot supply general language or video knowledge.


## Architecture and 2-bit sizing tests

The working scene encoder loads a 283 × 49 word embedding table and 14 × 49 query matrix. One cross-attention read selects prompt evidence. The recurrent block reuses the same 49 × 49 context key and value matrices across all four passes. Its position-wise ReLU MLP is 49 → 98 → 49. Explicit evidence overrides inferred links. A masked argmax with a fallback bias selects one of the alternatives for each attribute. The renderers compute RGB values from those 14 attributes, a seed, spatial coordinates and time. No learned video tokens or visual training data are used.

[capacity.py](capacity.py) is a separate hardware test. It uses synthetic 2-bit projection matrices, grouped-query attention, rotary positions, RMS normalization and a SwiGLU feed-forward block. It runs two visits to a whole stack over eight synthetic positions. There is no language vocabulary, video decoder or persistent token cache in this test. See [capacity.json](capacity.json) for measured allocations. The benchmark runs each size separately and frees the matrices on exit.

| Width | Unique layers | FFN width | Query / KV heads | Unique projection values | Packed weights incl. scale and bias |
|---|---:|---:|---:|---:|---:|
| 3,072 | 30 | 8,192 | 24 / 8 | 3,019,898,880 | 0.88 GiB |
| 4,096 | 32 | 14,336 | 32 / 8 | 6,979,321,856 | 2.03 GiB |

These tests demonstrate short forward passes and memory fit only. Neither synthetic stack is used by Generate.command.

## Direct text-to-video experiment

Both Compose.command and Direct.command run this model on Metal.

Run from the experiment directory on the Mac with Metal access.

```sh
.venv/bin/python test_direct.py
.venv/bin/python direct.py 'a beautiful girl on the beach' --size 7b --compare 'a passenger jet in the clouds' --out outputs/beach
.venv/bin/python direct.py 'red moving right on a blue background' --size 7b --out outputs/motion
```

[direct.py](direct.py) uses a fixed deterministic initializer. It creates four-level packed projections in RAM with FP16 scales and biases per group of 64. The byte table, activations and output processing use higher precision. It does not load reference media, train or read checkpoints. A causal sequence of word pieces and 240 Fourier space-time queries pass together through the transformer. Visual positions can attend to the entire text and all other visual positions. The same stack is run twice by default. RMS normalization, grouped-query attention with rotary positions, and a SwiGLU MLP are used for each visit. A 64-channel head yields a 4 × 6 × 10 feature grid. Interpolation and a nonlinear per-pixel RGB projection produce 320 × 192 frames at 24 fps by default. Those frames contain four temporal feature slices worth of information.

The only input to the RGB decoder is the 64-channel feature grid. [Tests](test_direct.py) check prompt sensitivity, exact text reconstruction and the absence of a color overlay. Differences between prompts only demonstrate sensitivity to input.

### Historical results

Older runs used individual byte tokens and an optional hand-authored [color and motion function](color_head.py). The current transformer launchers no longer import that function. The motion control below measures the earlier rule.

The [7B beach run](direct-7b/report.json) used 6,980,632,768 values in the transformer and input/output projections. Its [beach frame](direct-7b/image.png) and [airplane comparison](direct-7b/contrast.png) both lack recognizable subjects. The [motion control](direct-motion/video.mp4) produced a red region whose horizontal center moved from approximately 67 to 248 pixels. The [3B run](direct-3b/report.json) is also an untrained test. There is no evidence that more loops or more randomly initialized parameters solve subject grounding.
