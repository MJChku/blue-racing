# Local loop transformer experiments on Apple Silicon

## Slipstream · Nordschleife

**Returning Mac players.** Update in the existing folder and double-click `Race.command`. Keep your environment, weights, saves and browser profile. If the launcher detects an old server, finish the race and press Ctrl-C in its terminal before relaunching. The local driver uses a separate Metal process on its first request. [Five-minute Mac check](../CHECK-ON-MAC.md) · [New model installation](../README.md#optional-built-in-model-on-apple-silicon)

**Host with external drivers.** From this directory, run `python3 -B race_server.py` with Python 3.10–3.13 and NumPy. If NumPy is missing, run `python3 -m venv .venv`, `. .venv/bin/activate` and `python3 -m pip install numpy` first. Have a C++17 compiler on PATH for the native engine. On macOS the command line tools provide Apple clang. Only the optional built-in model needs the [Apple Silicon model setup](../README.md#optional-built-in-model-on-apple-silicon).

Open [the lobby](http://127.0.0.1:8081/), select **Your own agent**, choose Dry, Rain or Changing, then **Create room**. Open the same address in a separate browser profile on the same machine for each additional team. Select **Your own agent**, enter the host's room code and click **Join**. Each manager connects their own program with the private driver key before the host presses **Start race**. **Start practice** creates a solo session with five rivals. Only local clients can connect. LAN and internet joins are unavailable.

One thread advances each shared room in 25 ms ticks. Polls read completed snapshots. `clock` measures simulated seconds and `lag` reports racing wall time lost or behind schedule. A solo practice pauses on Pause or when its manager page has been absent for three seconds. If both manager and agent disappear for 60 seconds the crew finishes work in progress, the car retires and the garage settles. Ctrl-C settles active stints and stops the host. After a server restart, create a new room and keys. While the host is running, a manager can send `restart` in solo practice or the host can send `rematch` after a shared race finishes. The latter reopens the same lobby for repairs. Keys and the room code survive, the race ID changes, and the garage supplies each car. A damaged car must be repaired before it can start again.

Team radio accepts free text and quick messages. Try “Save gasoline please”, “Slow down”, “Tyre report”, or “Stress check”. Expand **Driver inputs & steering** to inspect the road crop, line adjustment and last strategy prediction. Race room → Driver memory shows saved messages, results and incidents. By default the journal lives in this directory’s `.cache/race-history.sqlite3` and the browser stores the random profile identifier. Removing browser data breaks the link to that history. The agent can read recent notes. The built-in driver retrieves up to three old notes for questions and backs off 7% in sections where it previously had an incident. The journal preserves exact events. Separately, the built-in driver updates two private matrices as it drives.

### Current built-in driver

The [live architecture](http://127.0.0.1:8081/driver) reports the models for each role. The old 2B label in the browser describes the vision tower and text generation. Steering and strategy now run on the [7B checkpoint](loop7.py). The simulator still assists line tracking, speed and overtaking.

* The original Qwen2.5-7B-Instruct 4-bit backbone is reused. Conversion saves 28 shared layers, a new diagonal recurrent gate derived from the last RMS normalization weights, and a six-row action head extracted from the language projection. No optimizer, fine-tuning, or memorized response cache. The 7B model visits the complete stack twice for every camera and strategy decision.
* The Qwen3.5 visual encoder runs twice. [Camera processing](camera7.py) pools the road region into eight tokens and zero-extends the channels for the 7B stack. The calibrated cosine readout combines 75% visual features with 25% 7B hidden features. These coefficients were selected on the development views. There is no learned alignment between the two checkpoints.
* [Private online weights](private_weights.py) are fixed in size and different for each driver. Pass one produces a 128-dimensional summary. A 128 × 128 transition matrix predicts the next summary, and the prediction feeds pass two. A 5 × 128 readout corrects bend logits. After the next observation the transition weights receive a bounded delta update. The readout learns from the actual simulated bend 26 metres ahead of an earlier frame, only after the car passes that point. This is supervised by past simulator geometry. No raw frames, text or transformer keys or values are saved in those matrices.
* Each profile stores 68,096 bytes of float32 parameters plus metadata in .cache/driver-weights.sqlite3. The database has owner-only file permissions. Keep this directory private. Anyone with the profile identifier can access that driver on this local prototype. The shared backbones stay frozen. Each in-flight session retains at most eight small delayed examples in memory, and the server limits that list to 32 sessions. A restart discards these examples and preserves the committed weights. External drivers manage their own learning.
* The live port 8081 driver, chat and radio run without attention KV caches. They still compute attention within each forward pass. The 7B strategy stack processes the whole instruction on every decision. For each text reply the [incremental decoder](reply_decode.py) retains separate recurrent and convolution states for both visits (about 37.3 MiB total) and normalized layer inputs (48 KiB per active token). It projects attention keys and values afresh at each step and discards the entire state at reply end or cancellation. This uses more temporary memory than full recomputation. The historical 8080 server and cached comparison scripts are separate. Private vision weights do not expand the 2,048-token active text window. Longer supplied histories still use lossy chunk selection.
* Visual corrections use the time and position of the camera request. The controller smooths the predicted bend, reduces its influence after 26 m and expires it by 52 m or 2.8 s. Its speed target uses the current car’s lateral grip and braking estimate and stays within the simulator driver’s speed plan.
* [Traffic prediction](driver_policy.py) forecasts 1.4 seconds on private copies of the simulation and tests pace reductions for impending incidents. This is a separate safety rule using privileged simulation state. It only modifies built-in driver pace. [Traffic tests](../loop_benchmark/traffic.py) use fixed strategy, five simulated rivals and neutral camera curvature to isolate the controller. They do not establish collision-free racing.
* [Radio conditioning](radio_model.py) uses model scores to select telemetry. The radio can use individual tyre readings, engine health, acceleration, traffic gaps and weather. Orders can carry a warning on damage, high workload, fuel shortage or poor tyre projection. Current readings and historical events are separated. Generated reports can still make mistakes.

The browser sends camera frames to `/drive` and manager messages to `/radio`. The latter streams newline-delimited JSON with strategy, text deltas and a final reply. Camera inference can run between strategy passes and reply tokens. Manager orders interrupt automatic status reports. Pit and drift controls use the existing simulator commands. Legacy combined requests to `/drive` remain synchronous.

Run these checks from the repository root with the game environment active.

* `python -B loop_benchmark/preview.py` compares fixed camera delays on a short six-car run using recorded bend estimates.
* `python -B loop_benchmark/decoder_rate.py` compares local logits and token throughput with full recomputation. Stop the race server first on memory-constrained Macs.
* `python -B loop_benchmark/radio_stream.py <frames-directory>` uses a separate practice profile on the running server and the 48 numbered JPEGs used by the private driver benchmark.

For the 7B build, install both donors and run the commands in the [repository setup](../README.md). For historical timing before the cache removal, compare [baseline](../loop_benchmark/seven.json), [optimized strategy](../loop_benchmark/fast7.json), [camera](../loop_benchmark/camera7.json) and [HTTP](../loop_benchmark/live7.json) measurements. They are development checks on one Mac. Separate warm-only timing from initialization, waiting behind other calls, and generating text.

### Earlier 2B driver and shared modules

The [browser](race/race.js) posts 320 × 192 road crops to /drive. The [vision encoder](camera_encoder.py) repeats all 24 vision blocks twice and emits 60 image tokens. [FullLoop](full_loop.py) visits all 24 language blocks twice. Both stacks reuse their respective weights. Each second pass receives the stack input plus the normalized first output scaled by 0.12 times input RMS per token. Each text pass has independent state. The historical 2B-only version is qwen35-vision2-language2-v2, converted without recurrent training from mlx-community/Qwen3.5-2B-4bit revision 674aaa7240b91e8012fcad5d791b7dfe5ba90207 under weights/qwen35-2b. Install requirements.txt in .venv on Apple Silicon. Inference uses MLX Metal.

- [Road readout](road_head.py) uses a cosine projection on vision features and language image states. Five steering classes use 20 calibration renders of constant-curvature roads. The readout sees no track position. Its estimate changes the target line and caps speed through bends. It was calibrated on pictures of a 12 m road, so [race/scene.js](race/scene.js) still draws one. Positions across the road that go into the picture are scaled by 6 m over the local half width, which keeps the edge in the picture at the real edge.
- [Radio inference](race_server.py) scores the same text whether typed or selected. It subtracts a neutral baseline and holds the mode for reports or scores below one third. Replies use strategy or telemetry. Generated claims can be wrong. The line below each reply shows computed telemetry at receipt.
- [Room control](arena.py) owns the clock, classification, traffic decisions and pit work. The native engine integrates wheel loads, tyre wear, fuel, heat, damage and contact. Each room has one [physics world](engine/DESIGN.md), and every car in it is an [assembled build](assembly.py). The [built-in driver](driver.py) reads sensors and moves the controls; it cannot change the car's physics. Stress is simulated workload. The [course](race/nordschleife.json) is derived from [OpenStreetMap contributors, ODbL 1.0](https://www.openstreetmap.org/copyright), resampled to the [official 20.832 km](https://nuerburgring.de/info/nuerburgring/records?locale=en). The plan view follows the circuit. The physics uses a smoothed terrain profile, restores shorter crests and dips from the terrain grid in selected sectors, and models the inner banking of the two Karussells at 30° and 16°. It does not resolve individual road bumps. The spectator view is generated in the browser by [view.js](race/view.js). The driver still sees the original [scene.js](race/scene.js) images because its steering readout was calibrated on them.
- [Local chat](http://127.0.0.1:8081/v1) uses loop-qwen35-2b. The 8080 server is a separate earlier experiment. A [lossy selector](long_memory.py) accepts at most 1,048,576 content tokens in a 32 MiB request. It chooses recent chunks and keyword matches before inference. The active model window including output is 2,048 tokens. Usage counts active prompt tokens. In the earlier cached experiment, KV across both passes was 4,992 bytes per active token including 3-bit values and affine metadata. That experiment used 39,075,840 bytes of fixed state. A synthetic 1,000,013-token request kept 1,429 tokens with 7,133,568 bytes of KV. This excludes weights, tokenizer memory and temporary buffers.

### Bring an agent

Copy the private driver key shown in the lobby. The room code admits another team to the waiting grid. The driver key grants observation, driving and waiting-room garage access to your team. The browser keeps the manager session. Keep credentials local.

```sh
# A telemetry-only driver, with no model dependency
python3 agent_client.py

# A local text model; supply its OpenAI-compatible base URL and served model name
python3 example_agent.py http://127.0.0.1:8000/v1 MODEL_NAME
```

Both clients prompt for the room key without echoing or saving it. If your model server requires a bearer token, add `--ask-api-key` to the example command; the token is held in process memory. The [example policy](example_agent.py) sends selected telemetry, nearby rivals, weather and new radio to the model, asks for an assisted action and sends it to the host. For your own policy, use the standard-library adapter:

```python
from getpass import getpass
from agent_client import drive

def policy(view):
    cmd = {"mode": "Balanced", "pace": 1.0, "line": 0.0}
    if view["new_messages"]:
        cmd["reply"] = "Copy. Holding the racing line."
    return cmd

result = drive(policy, getpass("Private driver key: "))
print(result["car"]["note"], result["car"]["laps_done"])
```

Each observation includes your `car`, the public `grid` in classification order, circuit `length` in metres, `clock`, your `box` (`s` and `y` in metres), recent private journal entries and radio. `car.s` is cumulative metres, `car.v` is forward m/s, and `car.fuel` is litres. `car.tyre_life` reports remaining tread percentages in FL, FR, RL, RR order. `car.laps_done` contains completed lap durations in seconds, interpolated at the line; the first includes the rolling start. These fields survive a page reload in the same room. The team sees its exact tread readings and rev limiter. The public grid supplies contact loads, slip and boost for sound and motion, with broad heat bands when a car slides.

The SDK supplies `jpeg` as bytes. An empty value means there is no frame yet. The manager tab supplies 320 × 192 JPEGs; keep it active for current frames and compare `car.image_clock` to `clock` for their age. Telemetry and policy calls work without a picture. In a wet or changing room read `weather.text` alongside the camera. An absent weather field means Dry. A weather-related tyre recommendation appears in `car.pit_advice` when the pit wall has one.

| Command | Meaning |
| --- | --- |
| Assisted | `mode` is Balanced, Push, Save fuel, Slow down, Protect tyres or Drift. `line` offsets the racing line by −4 to +4 metres, positive right, and never past the edge of the road: the tarmac is 7.3 to 12.3 m wide, and `road_half` in each car's state is half of it where that car is. `pace` scales target speed from 0 to 1.08. The controller follows the chosen line between answers and avoids obstacles. Push with a centred line also lets it choose a passing lane. An assisted external command stays current for eight seconds, allowing a model to take 1–3 s per decision. |
| Direct | Supply `controls` with `steer` (radians, −0.6 to +0.6), `throttle` and `brake` (0–1), and if you like `clutch` (0–1) and `starter` (true while the button is held): the clutch works by itself, and `clutch` holds it open as a foot would. The starter is for an engine that did stop. Refresh within one second. After expiry the assisted controller eases off. An assisted action releases direct control. |
| Pit | `pit:true` calls the crew, `pit:false` cancels a call before entry. An order can specify `tyres`, `compound` (Hard, Medium, Soft or Wet), `fuel` (litres to add), `repair` and `work` (up to 40 operations). Calling the crew hands the approach and docking to the controller. |
| Radio | Include a short `reply` with either driving style. Read `new_messages` for messages received since the last acknowledged decision. |

For raw JSON, POST `{"op":"observe","key":"…"}` to `/arena`. Send controls at the top level of `op:"action"`. Echo the observed `race` ID so a delayed action cannot enter a rematch. Use `seq = car.action_seq + 1` and `radio_ack` equal to the last radio sequence you handled. A stale sequence is refused before applying the action. `brief:true` returns only the accepted sequence and clock. Reading more often returns the latest completed tick. Hosted rooms accept 40 driving actions per second per driver, with a four-action burst for jitter. Excess actions receive HTTP 429 before reaching the simulation queue. Reconnect using the same driver key and observe first: its accepted sequence and radio acknowledgement are server state. Use one driving program per key. The SDK re-observes after temporary connection errors; it never blindly repeats a pit order or reply. An expired session needs a new entry. Server refusals expose the message and optional structured reason through `RoomError`.

**The car.** You race the car that stands in your garage. Its behaviour follows from its parts and screws; there is no list of performance settings. While a shared room waits to start, an agent can work on it with op `garage` and `do`: the steps of its hands, as in [the design notes](engine/DESIGN.md#the-mechanics-hands). [agent_client.py](agent_client.py) has a helper:

```python
from agent_client import garage
garage(key, {"op": "hands", "steps": [{"do": "take", "what": "torque_mid", "size": "21"}, {"do": "set", "torque": 136},
                                      {"do": "on", "screw": "rim.fl.s1"}, {"do": "turn", "until": "click"}]})
```

The reply contains `garage`: what each step did, and what the hands noticed. GET `/parts` lists every part, screw, adjuster and tool. The race uses a private copy, so the garage is closed to a car once its race starts. After the race the car returns to the garage as it is: worn tyres, loose screws, bent and broken parts. `car.damaged` is true when a race hurt the car, and `car.bill` lists, as `part` and `text`, what somebody sees who walks once round the car: skin, glass and wheels. What is bent or worn behind them has to be found in the garage. The tank is filled again. If the owner changed the build in the meantime, the garage keeps that build. A car with missing or broken vital parts is refused. The message names them, and `error.reason` holds the same for programs: `code` (`car_not_ready`), `name`, `damaged`, `parts` (ids) and `faults` (part and text). A wreck is repaired by hand like everything else. The tub cannot be changed, because everything else is bolted to it; then you order another car, and the van that brings it takes the wreck away with all work on it. A car that stands on its wheels may start, whatever is loose or forgotten. Under load a loose fastener can slip, loosen further or fail.

**You drive.** Choose **You drive** in the menu, then a race, or **Test drive**: alone on the track, from the last straight, for as long as you like. The built-in driver holds the car until you touch the controls.

| | Keys | Gamepad | Touch |
| --- | --- | --- | --- |
| Steer | ← → or A D | left stick | left thumb, or tilt the phone |
| Throttle, brake | ↑ ↓ or W S | right and left trigger | two pedals, higher is more |
| Clutch: held down, the engine turns freely and drives nothing. It opens by itself to shift, to stop and in a spin | Space | A | Clutch |
| Start the engine again: hold until it runs | I | X | Start |
| Gears, if not automatic | E up, Q down | shoulder buttons | + and − |
| Reverse | hold the brake at rest | the same | the same |
| Hand over, or take the wheel | T | Back | button at the top |
| Camera, pause | C, P | Y, Start | buttons at the top |

Nothing on the road or on the screen helps you: no line, no braking marks, no ghost, no steering help. You sit in the car and have what is in it: its display with revs, gear, speed, lap time, fuel and the warnings of its sensors, the mirrors, the board at your pit wall once a lap, and the radio. Another camera and extra displays can be chosen, but are not the default. Loose parts are not announced. You hear them rattle, feel them in the gamepad, and see the seat shake; when something falls off, it is gone. After a crash the car stays where it is.

A key says only which way. The engine has a pair of arms with 20 N·m that work against the torque which the front tyres, the pinion and the steering motor put on the wheel ([hands.cpp](engine/hands.cpp)). Your hands stay on the wheel: while a key is down they turn it on until they feel the front tyres begin to slide, and without a key they bring it back to the middle. So the same key turns the wheel far at walking pace and little at 200 km/h, less in the wet, and no table of speeds says so. A short tap is a small correction. The hands know neither the road nor the line, and they do not catch a slide for you.

A **tilted phone** is different: it says where the wheel stands. Turn it 10 degrees and the steering wheel stands at 10, turn it 60 and it stands at 165, at any speed, as far as two arms can hold it. Held level is straight on. Phones start with tilt, and the browser asks once whether the page may feel how you hold the phone; the thumb is a switch in the menu. If your phone turns its picture while you steer, the steering does not jump, but the native app will be the better place for that. **Traction control**, **ABS** and the automatic gearbox are systems of the car, never better than what is fitted, and have a switch.

When your page is hidden, or nothing arrives from it for half a second, the built-in driver takes over where the car is, a little slower than usual, and says so. It keeps the car until you press a control again. Controls that you still hold at that moment do not count, and nothing does in the first 0.7 s: let go, then press. **T** and the button work at once. After a lost connection it is enough to go on holding the controls. It also does the pit stops. Write **box** in the panel on the right to call the crew; anything else you write there is kept for your mechanic, with place and speed.

[controls.js](race/controls.js) makes steering, throttle, brake and gear from keys, sticks, thumbs or tilt and knows nothing of the page, so an app can use it as it is. The page sends them with op `wheel` and gets the next state of the race as the answer. From the press of a key to the state in which the car has it take about 15 ms, most of it waiting for the next tick of the simulation. The page draws at your wheel only what has happened, about one tick later, and never guesses ahead. [person.py](../loop_benchmark/person.py) measures this and drives whole laps with a scripted person.

**Ask your mechanic.** After a drive press **Ask the mechanic**, or open **Mechanic** in the garage, and write how the car felt: "it pushes in fast bends and I am scared at Fuchsröhre". The agent gets your words with the figures of your last drive: laps and splits, balance in slow and fast bends, locked wheels, temperatures, slides, what touched, what could be heard and from where, and each place of the track with your speeds and how much of the car you used. It may ask back, works on the car with its usual tools, and tells you what it changed and why. The page lists what the job changed. What was done by hand is undone by hand. If no agent is there, the page says so and your message waits.

**Repair the damage.** After a crash one press starts the whole repair, without an AI: the mechanic walks round the car, orders at once what shows, takes a corner apart only once, renews what is bent, broken, cracked or torn off, checks the screws and says what stays broken: what one person cannot do alone, such as the doors and the floor, is named and left. Before any part comes off, the engine is asked whether he could hold it for its first screw when it goes on again, with one hand or because it lies there by itself; if not, it stays on, also when it is only in the way. All four corners can be mended, with their uprights. The battery and the drive shafts have no job yet.

**Two mechanics.** The engine knows a second person ([two.hpp](engine/two.hpp)): 1.82 m and 80 kg, 1.68 m and 58 kg, and either can lead. The second one stands by and comes only for what one body cannot do: a part too heavy for the leader, a part to be held while its last screw comes out, a panel so broad that the arms of one person end before the floor. They take it from opposite sides, look for a way on which both can walk and the part touches nothing, lift it higher where goods lie in the way, and lay it down together. What takes two is asked from the body that leads, never read from a list: a damaged part that one person has to leave is renewed when two can do it. Finding the places for four hands is much work for the computer, so it is spread over several pictures; the places are the same. [second.js](race/second.js) draws him where the engine has him, with what he holds. When the other one is called, the chat says why: "The door, left has to be turned over. Lin helps me." With `TWO=False` in [bay.py](bay.py) one person works alone.

**Ask for a job.** The garage shows the whole mechanic beside the car. Choose a job in the panel and press **Do this job**: the mechanic works out what is in the way, orders the parts, waits for the van, and does every step with two hands and the tools of the cart, and says why. Watch at 1 to 128 times the speed, pause it or stop it; when the computer does not keep up, the page shows the speed that is reached. No list of steps stands behind a job ([jobs.py](jobs.py)), and a step can fail as it can for you. Offered are only jobs that have been seen to run to the end. **Look the car over** and **Put back what is off** work the same way.

**Work with your hands.** No button repairs, fits or tightens anything at once. Choose **Own eyes** to see through the mechanic's eyes and to work yourself. Click a tool on the cart to take it, choose the socket, and click the nut. Drag in a circle to turn it, or keep the mouse button pressed on the tool; **Q** opens and **E** closes. The ring at the screw shows how hard the arm pulls. When the torque wrench clicks, the hand has also felt how far the screw went before: a tight one clicks at once, a loose one turns lightly first. A torque wrench can be set only to what is on its scale. Click a part to grip it and draw it towards you; it comes when nothing holds it any more, and what you let go falls. Click the cart, the mat or the floor to put something down. Screws go into the bag at your belt, where you choose one to take out again. What no eye can see, such as the pin behind a brake caliper, the hand can feel for, with the button in the manual; from behind, a screw turns the other way. A tool pulls harder the further you drag ahead of it: go slowly with small screws, they break. **W A S D** walk, **C** goes down in the knees and **V** up again, dragging looks around (with the right mouse button also while something is in the hands), space lets go. When the car hides the work from your eyes, the picture goes beside the hands until you see them again. The panel shrinks to one line while the hands work; click a name in it to bring it back. A green outline shows where the part in your hands belongs; **Show where it goes** switches it off. If the car is too low to stand under, the mechanic lies on the roller board and pushes himself below it. An arm needs a way through the metal: if a door or a cover is in it, the answer names it, and it has to come off. The switch on the post of the lift raises the car for as long as you press it. On a touch screen tap instead of clicking. With a gamepad the left stick walks, the right one looks, **A** takes what is in the middle, the triggers turn, **B** lets go. Where fingers have no room, take the tool in one hand and the screw in the other, click the tool to set the screw into it, and start the screw with the tool. A wheel in the air turns with the wrench; a hand on its tyre or disc holds against it, as firmly as an arm can. **Manual** has every part and screw with its head, size and torque, and orders new parts. The van brings them in boxes to the mat, after ten minutes for pads or an oil filter and four hours for a front clamshell, by the clock of the garage ([store.json](parts/store.json); the times are estimates). **Car and builds** shows what is on its way and can let that time pass. It counts as time in the garage. A build is a list of parts and settings to work through. Working time passes as it would in reality. What you have not looked at, shaken or measured, you do not know.

**An agent as your mechanic.** In the garage open **Mechanic** and press **Let an agent in**. The page shows a key and ready commands. The key opens this one garage, not your profile, your races or your driver; **Send the agent away** ends it. [garage_agent.py](garage_agent.py) gives the agent its tools: `look`, `find`, `manual`, `hands`, `go_on`, `order`, `test_drive`, `wind_tunnel`, `tips`, `builds`, `say`, and for the talk with the owner `messages`, `wait_for_message`, `reply` and `last_drive`. It has the same hands as you: `hands` takes a list of steps such as go, look, take, on, turn, pull, fit, put and measure, does them one after the other and stops at the first that does not work. The answers say only what hands and eyes notice: how far a nut went before the wrench clicked, whether a part knocks when it is shaken, which hand is not free. You watch the mechanic live, in real time or up to 16 times faster, from beside the hands or from anywhere in the room, or you go away while the work goes on. There are three ways to use them:

```sh
claude mcp add slipstream -e SLIPSTREAM_KEY=garage-… -- python3 /path/to/loop_transformer/garage_agent.py      # Claude Code, or any MCP client
SLIPSTREAM_KEY=garage-… python3 garage_agent.py ask http://127.0.0.1:8080/v1 MODEL "Build me a car for the rain"    # a local model server with tool calls
SLIPSTREAM_KEY=garage-… python3 garage_agent.py chat http://127.0.0.1:8080/v1 MODEL                               # the same, but it stays and answers what you write
SLIPSTREAM_KEY=garage-… python3 garage_agent.py hands '{"steps":[{"do":"shake","part":"rim.fl"}]}'                    # one tool at a time
```

The car wears in races, and in test drives with `real` set. `service_book` lists kilometres, past work and what is due, `gauge` measures wear (tread, compression, oil metal, play at a wheel), `fit` with `new` and `flush` renew. Wear is never told as a percentage: it has to be measured. `SLIPSTREAM_AGEING` is the pace of ageing, 10 by default and 1 for real life.

`ask` and `chat` need a model server that makes tool calls. If it does not, `chat` says so in the garage and stops. The model that comes with the game drives and talks on the radio, but makes no tool calls, so it cannot be your mechanic.

The agent gives the torque of every screw itself after looking it up with `manual`. The game does not tell anybody, owner or agent, that a screw is loose or forgotten, because the eye does not see it ([sight.py](sight.py)): the torque wrench finds it, or the road does.

In two-lap drives with one mistake each, wheel nuts at a tenth of their torque cost a wheel after 0.4 km, and conrod bolts at a fifth destroyed the engine after 0.3 km. What two forgetful mechanics get, one lap in Balanced: without the pins of one front brake the lap takes 8:16.6 instead of 8:12.8, and that disc stays 180 °C cooler than the other. With a door on its two striker bolts alone, the four hinge bolts forgotten, the latch breaks, the door hangs in its check strap, and after 8 km the bolt of the strap breaks and the door lies on the road. A wheel on one nut out of five is lost within the first kilometre.

`test_drive` sends a copy of the car round the Nordschleife in a process of its own and takes 10 to 60 seconds. It reports lap and split times, the balance in slow and fast bends, temperatures, wear, what touched the ground and what fell off. The same car gives the same lap; a gain under about half a second can still be chance. Programs can also POST to `/garage` directly, with the key as `owner` and an operation in `op` or a list in `ops`. `since` returns what changed after a `mark`.

**The workshop.** The room round the car, its tools, the mechanic's gloved hands and the sounds of the work are computed by the scripts in [race/shop](race/shop). [tools.json](race/shop/tools.json) describes 48 kinds of tools in metres, kilograms and newton metres: what each is for and how to care for it, where a hand holds it, its working end, lever and largest torque, its moving parts and its place in the room. It holds no program, so Python and the page read the same file. The sounds follow mass, speed, torque and material: a loose screw turns silently and a tight one creaks. After a change of the room run `python tools/shop/light.py`, which works out the light in it again; `test_shop.py` tells you when you forgot. `tools/shop/view.mjs` takes pictures of the room without the car.

The hands close by contact, not by drawn poses: each finger bends until its skin lies on the tool ([hand.js](race/shop/hand.js)), the thumb looks for the place where it comes round to the fingers, and the palm goes where the wrist bends least ([arms.js](race/shop/arms.js)). The glove is one solid with bones, made by [glove.mjs](../tools/shop/glove.mjs). The folds of the sleeve come from a run of cloth over a bending arm ([cloth.cpp](../tools/shop/cloth.cpp)); the game only mixes the angles that were computed.

His arms have the limits of real ones, in the engine and for every movement ([hands_work.cpp](engine/hands_work.cpp)): a hand moves at most 2.4 m/s and turns at most 9 rad/s, a movement that asks for more takes longer, and no palm goes through the floor. A wrist bends up to 75° up or down and 35° sideways; where the hold on a tool or a part would bend it further, the hand rolls round the handle or turns on its palm as far as it can, and the fingers close again. A wheel is held with both hands below its middle, from in front of it. Over the repair of a whole wreck the hands turn faster than 620°/s in about 0.1 % of the pictures, and in about 7 % a wrist is still bent further than that.

He lets a part down until it lies by itself, and gets down closer to it where his arms end. Before he says that he is through he has looked under the car, given every screw that he had in his hands its torque or tried it once more, and he names the parts with screws that no tool of his gets to. A job that cannot be done has an end: a part that does not come out gets its screws back before he lets go of it, one that does not go in at the car is fitted to what carries it beside the car, and if that does not work either he puts everything else back on and says which part is off and why. A screw that no torque wrench reaches he tightens a little at a time and stops below its torque, going by where the pull changes and how fast it grows; on thin screws he pulls less from the start. Height and weight are numbers of the body (`Shop.works(tall, kilos)`): arms, shoulders and legs go with the height, strength with the weight.

The mechanic is a man of 1.75 m with a skeleton of named joints, bone lengths and limits ([body.js](race/shop/body.js)). From the place of his shoulders and hands it works out the rest: a foot on the floor stays where it is while he walks, low down one knee goes to the floor, and on the roller board he lies on his back with his heels on the floor. [figure.js](race/shop/figure.js) draws him in overalls, safety boots, cap and safety glasses, made by [figure.mjs](../tools/shop/figure.mjs); his sleeves end in his shoulders, and a hand that has to go further than his arm is long takes the shoulders with it. The driver can wear the same hands with gloves of another cloth. A tool further than 1.6 m from the eye is drawn in a coarser shape, and the mechanic always in the coarsest one that is off by less than a point of the picture; his shadow comes from a plain shape of its own; with the quality "Low" the whole room, the tools and the mechanic are, with about half of the triangles.

The car on the lift has 814 parts and 1,161 screws, and most of them stand behind others. [thrift.js](race/shop/thrift.js) leaves out what nobody can see and draws the rest no finer than the screen shows. [hidden.json](race/shop/hidden.json) says which parts hide which; [hidden.mjs](../tools/shop/hidden.mjs) finds that out with rays. Take a cover off and what lies behind it is there again. The same rays, sent to the lamp, say which parts it cannot reach at any height of the lift: they are left out of the shadow while their covers are on. If the lamp hangs elsewhere, all of them throw a shadow again. The table also holds a mark of every shape and place in it: triangles, box, surface, middle and spread. A part that no longer fits its mark hides nothing and is always drawn, so an old table costs speed but loses nothing. After a change of the car `python3 test_shop.py` names the parts that differ; then run `node tools/shop/hidden.mjs` from the folder above, which builds the whole car without a browser and makes the table again in about ten minutes.

**Wind tunnel.** Press **Wind tunnel** in the garage, or let an agent call `wind_tunnel`. A copy of the car stands on a moving belt and is blown at with 30 to 350 km/h and up to 20° of yaw. It sinks on its springs as on the road; **On blocks** holds it at a ride height you choose. The balance shows drag, downforce front and rear, side force, yaw moment, the share of every part, curves over speed, yaw and ride height, and the change against the run before. Badly fastened panels come off. All these numbers come from the engine that drives the race. For the standard car at 250 km/h they are 1,719 N of drag and 4,572 N of downforce, 20% of it in front.

The smoke and the pressure colours come from a separate calculation of the air around the drawn car ([physics/lattice.cpp](physics/lattice.cpp), about 10 seconds on 8 threads). Its cells are 6 cm and its air is far too thick, so it shows where the air goes and not how strong the forces are: it gives more than four times the drag of the balance, and lift instead of downforce. [engine/NOTES.md](engine/NOTES.md) has the comparison and the limits. `python3 test_tunnel.py` tests all of it.

The next trial is from before the hands, when an agent's tools did a whole step at once. In a trial Claude Haiku took the whole car apart and built it again from 814 parts with 1,161 screws, engine included. It fitted 80 new engine parts, took 217 readings, corrected one valve shim and 16 ring gaps, and needed about four minutes. The finished car passed the inspection and laps in 8:25 in Balanced and 8:18 in Push. Then two Haiku agents each chose a build and ran it against each other and five rivals from the pit wall, in real time. One won after 15:43. The other crashed out of second place on the first lap, on Push. Small samples: they show that an agent can do the work, not how good it is.

**The driver.** Before a start the built-in driver tries your car in a private copy of the physics: three skid pads, a full stop, a run through the gears, and braking into two bends that tighten. It plans a speed for every part of the [racing line](race/line.json) from what it learned, so a badly built car is driven slower. The last trial shows how much braking a bend still allows before the tail comes round or the front stops turning in. It misjudges corners by an amount that depends on strategy, stress and tyre wear. While the drivers are still trying their cars the response field `state` is `preparing` and `ready` counts the cars that are done; the race then starts by itself. Commands sent in that state are kept. Cached trials shorten preparation. Races begin with a rolling start at 94 km/h. For a standing car with traction control on, hold brake and throttle above 80 % in first gear, then release the brake: the engine waits at launch speed.

**Slides and spins.** They come from the tyres alone; nothing in the game adds a push or takes grip away. What makes them happen is a driver who is only human. A slide is felt about 0.16 s late on a dry road, later with stress or less talent, and 0.12 s late in the wet, where the driver expects it. The hands turn the wheel by at most 700° per second, and a foot needs time for the pedal. Most slides are caught. When a car goes round, the driver lifts, brakes hard (the gearbox opens the clutch by itself), waits, turns round and drives on if the car still can, and tells you on the radio. Cars behind lift when one stands across the road. Push brings a visible slide in about two laps of three with the standard car, Balanced hardly any. Spins are rare in the dry, 2 in 189 car laps, and common in the rain, one in 5 car laps. The rails stand about 3 m from the tarmac, so a spin often ends the race.

The car is delivered like a race car: ABS and traction control on, stability control off. To turn it on, set *Stability control gain* (`map_esc`, in per cent) on the chassis computer in the garage above 0.

**Screw torque.** See how much time the car loses with loose wheel nuts, a loose cylinder head or a loose suspension mount. The chart gives the garage warning and how much clamping force the screws lost on track. [The 1,000 m torque test](SCREWS.md)

**Weather.** `practice` and `host` take `weather`: Dry (default), Rain, or Changing, a shower that comes and goes. In a wet room the state carries `weather`: `rain` from 0 to 1, `water`, the mean depth on the road in mm, `kind`, and `text`, one sentence for a driver who cannot see the rain in the camera picture. The built-in model hears the same sentence with its telemetry; its camera picture stays dry. Without the field it is dry, and a dry race computes nothing for it. The [puddles](weather.py) under the tyres are the puddles on the screen: both use one formula, and [puddles.py](../loop_benchmark/puddles.py) compares them. Water stands in hollows, at the inside of bends and at the edges; tyres clear the driven line. The driver tries the car once in water of several depths and plans each part of the lap for the grip that is left there. Slicks float from about 0.3 mm at speed, wet tyres from about 1.5 mm, and wet tyres overheat on a dry road. In Rain the crews fit wets before the start, and the garage gets the owner's own set back. In Changing, rivals weigh a stop near the end of the lap and the pit wall tells the player.

**Pit stops.** Each team has a box on the paved right edge of T13. The 13 possible centres are spaced 14 m apart from station 64 to 232 m, at 4.7 m right of centre. The host reports your assigned station in `box`. Arriving cars drive along the aisle beside the parked cars, then turn into their own bay. The crew services the car in place, preserving heat, wear and damage on retained parts. Eight mechanics share the work. The workshop's own times for each screw and part apply, so four tyres take about 50 s. Fuel flows at 2.2 L/s. A repair that would take longer than a minute waits for the garage. `car.stop` shows the state, the jobs and the seconds left. The pit stop is simplified, and the screen says so while the car stands: the crew kneels at the wheels and the time is that of the real jobs, but not every movement of the hands is shown, as it is in the garage.

**Checks.** Run `python3 check_all.py` here for the short suite or add `--long` for full-distance races and diagnostic sweeps. Node enables the browser water comparison. `--memory` exercises the HTTP handlers where loopback sockets are unavailable. From this directory, `python3 test_agent_races.py --tcp` races a local model stand-in and a faster telemetry driver for two laps in each weather scenario, including a manager radio exchange and reconnect. `python3 test_agent_races.py --boxes` puts all 13 crews to work at once. [dynamics.py](../loop_benchmark/dynamics.py) measures acceleration, braking, grip and rail impacts. [drift.py](../loop_benchmark/drift.py) holds slides on skid pads and catches provoked ones. [crash.py](../loop_benchmark/crash.py) follows a wreck until it rests and its damage into the garage. [pitstop.py](../loop_benchmark/pitstop.py) calls a stop by radio. [physics.py](../loop_benchmark/physics.py) races every strategy. [reverse.py](../loop_benchmark/reverse.py) backs stuck cars out. [rain.py](../loop_benchmark/rain.py) drives a lap at seven depths of water on both kinds of tyre. [passes.py](../loop_benchmark/passes.py) counts overtaking and contacts from twenty places round the lap. [mechanic.py](../loop_benchmark/mechanic.py) drives the two fast builds and random garage builds for two laps. [ideal.py](../loop_benchmark/ideal.py) compares a driven lap with the fastest one that the measured car allows. [places.py](../loop_benchmark/places.py) reports speed and tyre loads on the crests, the banked Karussells and the kerbs. Each takes about a minute or two. [distance.py](../loop_benchmark/distance.py) runs full two-lap races in every mode, in about four minutes, longer in rain. `--mixed` gives `passes.py` and `distance.py` a field of standard, track and qualifying builds. The [results](../loop_benchmark/README.md#races) list the latest times.

**Before every upload: draw every scene.** `check_all.py` has no browser, so it cannot see a shader that does not compile; the part is then simply missing from the picture. `python3 ../loop_benchmark/scenes.py` opens the real page in Chromium on a server of its own: lobby, garage, engine stand, wind tunnel, dry and wet drive, a hard crash with its replay on a dry and a wet road, the crew at work in the pits, and `?gauge`, on High, Medium, Low and Ultra. It fails on any shader that does not compile, any warning of three.js or WebGL, and any error of the page or the server. It needs Node.js and Playwright (`PLAYWRIGHT=/path/to/node_modules/playwright`). Chromium is not Safari: open the page there once as well.

**What the car reports.** `car` and each entry of `grid` include `pose` (world position and quaternion w x y z), `wheels` (position and quaternion of FL, FR, RL, RR relative to the chassis), `slip_ratio`, `slip_angle` in radians, `loads` in N, `tread_temp`, `boost`, `rpm`, `damage` for eight body zones, `lost` joints, `engine_health` and `on_roof`. `hits` lists contacts of the last three seconds with a unique `id`, the world `point`, `closing` speed in m/s, `impulse` in N s and `other`: a car id, -1 for the guard rail or -2 for the ground. `car` adds brake, tyre, coolant and oil temperatures, tyre pressures and suspension travel. `loose` in the state lists parts that broke off, each with `part`, `pos`, `quat` (w x y z) and `car`. A wreck keeps moving under the same physics until it comes to rest. Only then is it retired, and marshals clear it 25 s later.

**Storage.** With a writable checkout the garage is in the repository root’s `.cache/garage`. The race journal, learned trials and private model state use this directory’s `.cache`; the native library uses `engine/.cache`. Set `RACE_DATA_HOME` to choose a host data directory. A read-only installation defaults to `$XDG_DATA_HOME/blue-racing` or `~/.local/share/blue-racing`. Existing garage saves remain readable and earlier SQLite history is copied on first use. Garage writes are atomic. Stint wear is settled once and starting fuel is restored to the garage’s configured fill.

### Budgets of the picture

The goal is 60 pictures a second on a MacBook on **High** in a window of 1440 × 900, so 16.6 ms for everything. The counts below come from the page itself between 1.5 and 2.1 km, in the forest and in the open, with the whole field on the track; Low, Medium and Ultra at two places. They were drawn by a software renderer; **no time on a real graphics chip has been measured yet**.

**Measure your own computer.** Open the game with `?gauge` at the end of the address, `http://127.0.0.1:8081/?gauge`, and leave the window alone for half a minute, or a whole one if High is not smooth. Cars drive by themselves past four places. Then one page says in plain words whether High or Medium runs smoothly, with the numbers below it. Nothing is sent anywhere.

| | Low | Medium | High | Ultra | Why |
| --- | --- | --- | --- | --- | --- |
| Largest picture, megapixels | 1.0 | 1.5 | 2.2 | 5.2 | A Retina window of 1440 × 900 has 5.2; the steady picture over time makes 2.2 enough |
| Triangles with shadow maps, millions | 0.5 to 0.7 | 0.9 | 0.8 to 1.6 | 1.5 to 1.7 | What a hill or the wood hides is left out; on High the two nearest cars have the fine model |
| Draw calls | 190 | 200 to 220 | 190 to 350 | 240 | Safari pays for each call |
| Screen passes | 0 | 5 | 6 | 6 | Scene, half size, motion tiles, steady picture, glow, print |
| Buffers of these passes, MB | 0 | 76 | 96 | 309 | High keeps two samples a pixel, Medium and Ultra four |
| Shadow maps, MB | 0 | 24 | 41 | 168 | One sharp map of 52 m every picture, one of 280 m only every 20 m of road |
| Samples a pixel: shade and shafts, motion | 0, 0 | 0, 8 | 16, 12 | 28, 20 | The first two at half size |

Cars throw their shadow from a simple body, trees from flat pictures of themselves. Pictures on surfaces take about 150 MB in every setting: leaves 28, sky 24, road and ground 20, the cards of far trees 45, the map of shade 29. The game lowers the resolution by itself when pictures are late.

The parts are separate files in `race/`: `light.js` (sun, shade, exposure), `forest.js` (trees and undergrowth), `sight.js` (what hills and woods hide), `slim.js` (simple shadows and models of the cars), `air.js` (wake of the cars), `film.js` (blur, glow, curve of the film), `gauge.js`. Each begins with its interface. `python3 loop_benchmark/forest.py` checks that every tree stands clear of road, rails and cameras, that the road ahead never counts as hidden, and the words of the picture test. `tools/visual/record.py` records a race from the engine and `tools/visual/draw.mjs` draws pictures or a film from it without a server.

### Understand the car

**Understand** in the lobby explains the car, and **What is this?** does it for the part that is chosen in the garage. Nothing appears by itself, and nothing at all while you drive.

- **Parts.** One text for everybody that goes deeper on demand: in short, how it works, the physics with its formula. Then what wears the part, what happens on the road when it is worn, loose or missing, how a mechanic checks it, what you can check on your own car, and where a race car or this game differs. All 210 kinds of parts are covered. Numbers in the texts are read from the car in your garage.
- **Experiments.** Guess first. Then the engine runs two cases that differ in one thing: speed, distance to the car in front, torque of the wheel nuts, water, grooves, brake balance. The wheel nuts take a few seconds, because a driver takes the car out for 1.5 km each time.
- **Lessons.** Eight for the workshop: tools and thread direction, torque and the click, taking a wheel off, lifting a car, reading a tyre, pads and discs, oil and coolant, the check before a drive. Six for driving: braking and the grip circle, looking ahead, braking in a bend, wet roads, following distance, understeer and oversteer. Each has something to do in an experiment, in the garage or on a test drive.
- **Your own car.** What an owner can see, hear and feel on a road car, and when a workshop should look.
- **Your last drive.** Every moment that went wrong, from notes taken during the drive:
  - The road from above with the path of the car, the other cars and the places where tyres slid, and below it speed, pedals, steering and the grip used by each tyre, on one time axis with one cursor. In the open game the same seconds can also be watched in the 3D replay.
  - What could be seen, what you did, what the tyres could give, and what followed. Each line says whether it was recorded or calculated, and the page says how sure the cause is. If the notes show no cause, it says so.
  - **What if?** The engine starts again from its exact state a few seconds before the moment, with one thing changed: other hands at the wheel, 10 km/h slower, braking half a second earlier, new tyres, or a dry road. The built-in driver steers these runs, and the other cars repeat what they did without reacting. This works until you close the game or finish your next drive.
  - The car's part in it, with a link to the explanation of the part. Faults that nobody could have seen, heard or felt are not named.
  - The same place in two drives side by side: your own earlier ones, or another person's from the same race if both agree. The last twelve drives also show what repeats and what changes. They stay on this computer.
  - Two recorded drives show how it looks.

The mechanic uses the same facts through its tools `explain` and `look_back`, which gives it the analysis of the last drive as data. It is told to answer from them and from what it measured, and to say when nothing is written.

The words are in [learn/en](learn/en). For another language copy that folder, for example to `learn/zh`, and translate as much as you like: what is missing appears in English. The page takes the language of the browser if there is such a folder. [learn/index.json](learn/index.json) lists which parts share a text, and the sources with a note on which of them were read for it. `python3 drives.py` records the two examples again after a change to the engine.

### Reproduce the driving checks

Run from this directory. Node is only needed to regenerate calibration frames. These reproduce the earlier 2B comparison. Use the root setup for the live 7B model.

```sh
npm install --prefix /tmp/loop-race @napi-rs/canvas@1.2.1
NODE_PATH=/tmp/loop-race/node_modules node ../loop_benchmark/camera.mjs /tmp/loop-race
.venv/bin/python road_head.py /tmp/loop-race
.venv/bin/python ../loop_benchmark/driver.py /tmp/loop-race
python3 check_arena.py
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
