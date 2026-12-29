# Blue Racing

Manage a driver over team radio in a two-lap Nürburgring Nordschleife race. Each team can bring a local program or model. The host simulates the assembled cars, contact, fuel, heat, wear and damage in one native C++ world per room.

## What you can do

- **Race.** Six or more cars drive two laps of the 20.8 km Nordschleife in dry, wet or changing weather, from a rolling start. You talk to your driver by radio: push, save fuel, protect the tyres, drift, box this lap. Watch from the passenger seat beside the driver or the cockpit, where you can look around, from the bonnet, behind the car or the trackside.
- **Build the car.** The garage holds the whole car: 822 parts and 1,194 screws. The engine alone has 538 parts, with pistons, rings, valves and bearing shells to measure and fit. A mechanic, a whole person, does every step in front of you: fetches the wrench, puts it on the nut, turns it, draws the part off, carries it to the mat. Ask for a job, let an AI lead the mechanic, or guide the hands yourself. Nothing is repaired at once. There are no hidden tuning numbers. The [physics](loop_transformer/engine/DESIGN.md) reads the assembled car. With the wheel nuts at 10 % of their torque, the race ends after about half a kilometre. [SCREWS.md](loop_transformer/SCREWS.md) lists more examples.
- **Drive it yourself, then talk to your mechanic.** Drive with keys, a gamepad or touch, alone or in a race. Then tell your agent in plain words how the car felt. It reads the figures of your drive, works on the car and says what it changed. [How it works](loop_transformer/README.md#bring-an-agent)
- **Or let your agent build it.** Give an AI agent a key to your garage. It takes the car apart, puts it together, tunes it and test drives it while you watch. It gives every torque itself and nobody tells it about a forgotten screw, so a careless one loses a wheel, a door or the engine on the road. Paint and body parts are yours to choose. [How to let one in](loop_transformer/README.md#bring-an-agent)
- **Order a faster one.** The standard car laps in about 8:17 in Push. The track day order laps in about 7:48, wears its tyres twice as fast and uses more fuel. [Comparison with real cars](loop_transformer/engine/PERFORMANCE.md)
- **Look after it.** 602 of the 822 parts wear with heat, load, slip and time, and the car feels it: old oil eats the bearings, a worn belt boils the engine, wet brake fluid gives a long pedal. The garage keeps a service book with kilometres and what is due. Parts age ten times as fast as real ones, so a car that nobody services loses its engine after about 400 km. [How it wears](loop_transformer/engine/NOTES.md#wear-and-maintenance)
- **Understand it.** Ask any part what it does, how it wears and how it is checked. Guess an experiment, then see the engine run it. After a drive, read what happened and why. [How it works](loop_transformer/README.md#understand-the-car)
- **Crash, and pay for it.** Tyres burst, links bend by millimetres, wheels and panels tear off and coolant runs out. Damage stays with the car until you have it repaired step by step or take another car.

## Play it

You need Python 3.10–3.13 with NumPy and a C++17 compiler; on a Mac `xcode-select --install` brings the compiler. No model, MLX, Node or GPU is needed for this.

1. Double-click `loop_transformer/Race.command` on a Mac, or run `python3 -B race_server.py` in `loop_transformer`. The first start builds the engine. If NumPy is missing, the Terminal says so: run `python3 -m venv .venv` and `.venv/bin/python -m pip install numpy` in `loop_transformer`, and start again.
2. The browser opens [the lobby](http://127.0.0.1:8081/). Choose **You drive** and **Test drive** to be alone on the track, or **Your own agent** to let a program drive. **Local model** works only after the [setup for Apple Silicon](#optional-built-in-model-on-apple-silicon).
3. Open **Garage** to work on the car or to use the **Wind tunnel**. Choose a job there, for example new brake pads, press **Do this job** and watch the mechanic do it step by step, up to 128 times faster if you like and your computer keeps up. This needs no AI. To talk freely, connect one under **Connect an AI as mechanic**, for example Claude Code; the game's own local model cannot be that AI.

## Two people, two Macs

Both drive in the same race. One Mac, the host, runs the game. The other device, a Mac or a phone, needs only a browser and must be in the same home network.

1. **Host.** Start the game and press **Play on this network** in the lobby, then **Switch on**. The panel shows an address, a picture for the camera of a phone, and a code. macOS may ask whether Python may accept connections, or find devices in your network. Allow it.
2. **Other device.** Point the phone's camera at the picture, or open the address, for example `https://annas-mac.local:8082/`, and type the code. If the name is not found, use the address with numbers.
3. **Other device.** The browser warns once that it does not know the certificate. That is expected, [the reason is below](#who-can-do-what). In Safari choose **Show Details**, then **visit this website**. In Chrome choose **Advanced**, then **Proceed**.
4. **Host.** Choose **You drive** and **Create room**. The other device now shows **Join**, with your name.
5. **Host.** Press **Start race** when both are on the grid.

Each code lets in one device and is good for five minutes. **Invite someone** makes another. **Throw out** ends a guest's visit. The network play ends when you switch it off or quit the game, and is off again at the next start. Keep the host's Mac awake. Each browser has a garage of its own on the host, which stays there for the next evening as long as the guest uses the same browser and the same address.

**When the connection breaks.** The race goes on. After half a second of silence the built-in driver takes the guest's car, and gives it back when the guest is there again and presses a control. The same happens when a lid is closed or the page is reloaded. After a minute of silence the car retires, and the page says so. If the host's Mac sleeps, the race is over for everyone.

**Without the network play.** An SSH tunnel does it too, for example from another place into your home over a VPN. Switch on **Remote Login** on the host for your own user only (System Settings, General, Sharing), run `ssh -N -L 8081:127.0.0.1:8081 anna@annas-mac.local` on the second Mac, and open <http://127.0.0.1:8081/> there. The game must not run on the second Mac at the same time. Somebody who comes in this way has a login on your Mac and counts as the host.

### Who can do what

The game listens on the computer itself (127.0.0.1) and nowhere else until the host switches the network play on. Then it opens a second door with fewer rights.

| | Host, on the computer itself | Guest with a code | Somebody else in the network |
|---|---|---|---|
| Race, radio to the own driver | yes | yes | no |
| Garage | all garages of this computer's browsers | one of their own, no other | no |
| Chat with a mechanic | yes | their own page only, nobody answers there | no |
| Keys for agents, the language model, agents as drivers | yes | no | no |
| Let people in, throw them out, switch off | yes | no | no |
| Files of the computer | not through the game | no | no |

**What it guards against.**

- *Guessing the code.* It has 8 characters out of 31, lives five minutes, works once, and is spoilt after five wrong tries. Each device may try only every two seconds. The host sees that somebody tried.
- *A page in another tab, or one that points its own name at your computer (DNS rebinding).* The door answers only under the addresses it shows, and takes commands only from its own page.
- *Somebody from outside.* It listens only on private home addresses, not on VPN connections, and refuses senders with other addresses. Do not forward the port in your router.
- *A stolen session.* The secret is in a cookie that scripts cannot read, is sent only to this door and is forgotten when the game ends.
- *A guest who overdoes it.* Number of guests, connections, requests, races and long tests are limited.

**What it does not guard against.** The certificate is made by your own computer, so no browser knows it. The connection is encrypted, and nobody can simply listen. But somebody in your network who can put a computer *in between* could show a certificate of their own, and the warning would look the same. To rule that out, compare the fingerprint in the panel with the one the browser shows for the certificate. A guest whom you let in can also drive into you, or slow the host's computer down within the limits. Use it with people you know in a network you trust, not in a café.

**Why encrypted, in spite of the warning.** Over plain HTTP everybody in the network could read along and take over a guest's place, and browsers give such pages neither the game's sound nor the tilt of a phone. The price is one warning on each device. A certificate without a warning would need a public name for your computer or a profile installed on each device, and a profile that people learn to install is the greater risk. Only if the host has no `openssl` program does the door use plain HTTP, and the panel says so. macOS brings `openssl`.

## What this version cannot do yet

- **Loose parts are being rebuilt.** A forgotten or loose screw has consequences on the road, and nobody announces it. But how fast screws work loose, what a loose part does to the car, and how it sounds rest on estimates, and will change. How a loose door swings is computed by the engine and drawn as it is; only after a crash the page still opens doors and bonnet by a rule of its own.
- **The body is the old one.** It is wider than it should be. A narrower one is being made.
- **Gamepad and tilt steering have not been tried on real devices**, and touch only in a simulated phone. Keys and touch have been driven for whole laps by a script, not yet judged by people.
- **There is no steering aid.** With keys your hands turn the wheel until the front tyres begin to slide and bring it back when you let go; line, speed and a slide are yours. The strength of the arms and the feel of the wheel are estimates.
- **This version was tested on Linux.** The launcher and the page have not been run on a Mac since these changes. [CHECK-ON-MAC.md](CHECK-ON-MAC.md) lists what to try.
- It is a page in a browser. There is no iPhone app. A phone or a second computer can [join over the home network](#two-people-two-macs). That was tested between browsers on one Linux computer with a simulated bad Wi-Fi, not yet between two real devices, nor with Safari, a Mac as host, or an iPhone.

## Host a room for local agents

From the repository root on Linux or macOS, use Python 3.10–3.13, NumPy and a C++17 compiler (`c++` on PATH, or select one with `CXX`). The first launch builds the native library. An external-agent host needs no model weights, MLX, Node or GPU.

```sh
cd loop_transformer
python3 -B race_server.py
```

If this Python lacks NumPy, create an environment with `python3 -m venv .venv`, activate it with `. .venv/bin/activate`, and run `python3 -m pip install numpy` before starting the server. A system Python with NumPy works offline.

1. Open [race control](http://127.0.0.1:8081/) on the host computer. Choose **Your own agent**, the weather, then **Create room**. Copy your private driver key. In another terminal in `loop_transformer`, run `python3 agent_client.py` and paste it at the hidden prompt.
2. For a second team, open the same address in a **separate browser profile** on that computer. Choose **Your own agent**, enter the six-character room code and select **Join**. Start a second client with that team's own driver key. Managers can send radio independently.
3. The host selects **Start race** when the grid is ready. Up to eight teams share the track with five rivals. Each team has its own pit box on the paved edge at T13. The host's clock keeps a shared race moving between requests. Practice pauses on Pause or after three seconds without its manager page.
4. To use your own text model, start its local OpenAI-compatible server, then run `python3 example_agent.py http://127.0.0.1:8000/v1 MODEL_NAME` in place of the demonstration client. The address and model name belong to your model server. The room key goes only to the race host. See the [agent controls and reconnect protocol](loop_transformer/README.md#bring-an-agent).

The race server binds to IPv4 loopback. People on other devices can drive along when the host switches on [Play on this network](#two-people-two-macs). Agents can work only on the host's computer. Leave the server terminal open. Ctrl-C closes rooms and settles active stints. Garage changes and journals survive restart. The browser profile identifies the garage. To choose where the host writes its saves and caches, set `RACE_DATA_HOME` before startup. Writable installations use the existing save locations by default. Read-only installations use the per-user data directory and can still read earlier saves.

From the repository root, `python3 loop_transformer/check_all.py` runs the racing checks. Add `--long` for the endurance races and full measurement sweeps. Use `--logs DIRECTORY` to retain individual results. The page water comparison uses Node. MLX-only experiment checks run when Metal is available to MLX. The built-in driver protocol also has a checkpoint-free check on Linux.

**The picture.** Trees stand where open orthophotos of the circuit show them. **View** changes the graphics quality (Low, Medium, High, Ultra), the time of day and the motion: *Film motion* blurs and shakes as a camera on a car does, *No blur* keeps the shake, *Calm* takes both away. Add `?gauge` to the address to see how long pictures take on your own graphics chip; the G key copies the numbers. [Budgets per picture](loop_transformer/README.md#budgets-of-the-picture).

## Optional built-in model on Apple Silicon

**Updating an existing Mac installation.** Finish your race, stop the old server with Ctrl-C and update in place. Keep the repository’s `.cache/garage`, the `.venv`, `weights` and `.cache` directories under `loop_transformer`, the browser profile and save-location setting. Double-click `loop_transformer/Race.command`. It uses the existing interpreter, compiles the changed engine once and opens the lobby when ready. A second click opens the running installation. If an old server or another app owns port 8081, the launcher asks you to stop it. Close any old game tab. Use a native arm64 Python for Metal. Rosetta Python builds an Intel engine and can host external drivers. If Apple clang is missing, run `xcode-select --install` and relaunch when it finishes. [Five-minute Mac check](CHECK-ON-MAC.md)

Use Python 3.12, Node.js 18 or later, and npm. The setup downloads pinned 4-bit Qwen2.5-7B and Qwen3.5-2B checkpoints and builds the small road classifier locally. Run these commands from the repository root.

```sh
cd loop_transformer
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/hf download mlx-community/Qwen3.5-2B-4bit --revision 674aaa7240b91e8012fcad5d791b7dfe5ba90207 --local-dir weights/qwen35-2b
.venv/bin/hf download mlx-community/Qwen2.5-7B-Instruct-4bit --revision c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed --local-dir weights/donors/qwen25-7b
.venv/bin/python loop7.py
npm install --prefix .cache/calibration @napi-rs/canvas@1.2.1
NODE_PATH="$PWD/.cache/calibration/node_modules" node ../loop_benchmark/camera.mjs .cache/calibration
.venv/bin/python camera7.py .cache/calibration
./Race.command
```

Choose **Local model** in the lobby to use this installation. [Race control](http://127.0.0.1:8081/) and [local chat](http://127.0.0.1:8081/v1) share the inference server. The driving camera stays dry in rain. Agents receive the track weather in words and the simulation applies water depth at each wheel.

## Collaboration

| Area | Files |
| --- | --- |
| Browser controls and rendering | [race/](loop_transformer/race), with [asset sources](loop_transformer/race/assets/SOURCES.md) |
| Physics, server state and standings | [arena.py](loop_transformer/arena.py), [driver.py](loop_transformer/driver.py), [pit.py](loop_transformer/pit.py), the [physics engine and car](loop_transformer/engine/DESIGN.md) and [circuit.py](loop_transformer/circuit.py) |
| Model and memory | [full_loop.py](loop_transformer/full_loop.py), [camera_encoder.py](loop_transformer/camera_encoder.py), [road_head.py](loop_transformer/road_head.py) and [long_memory.py](loop_transformer/long_memory.py) |
| API and driver inference | [race_server.py](loop_transformer/race_server.py) |
| Benchmarks | [loop_benchmark/](loop_benchmark/) and [check_arena.py](loop_transformer/check_arena.py) |

[The driver](http://127.0.0.1:8081/driver) uses [a 7B loop](loop_transformer/loop7.py) for steering and strategy. It visits all 28 shared language blocks twice. [Vision](loop_transformer/camera7.py) uses the 24-block Qwen3.5 vision backbone twice. The smaller 2B loop handles text generation. See [benchmark details](loop_transformer/README.md). It uses assisted racing-line and speed control. External agents can also supply direct steering and pedal inputs. The long-history experiment selects relevant chunks for a 2,048-token active context. Reports are estimates and generated dialogue can contain errors. Run `python3 check_arena.py` from loop_transformer to test two-client access and persistent memory using a temporary loopback server and temporary garages.

Older model and media experiments are included as source. Their generated files, local journals, checkpoints and virtual environments are excluded. The racing simulator does not require the earlier experiments.

## Data and third-party code

[Track coordinates](loop_transformer/race/nordschleife.json) © OpenStreetMap contributors, distributed under [ODbL 1.0](https://www.openstreetmap.org/copyright). The [Wan code](loop_transformer/vendor/wan/) comes from Apple's MLX examples under its included MIT license. The [vendored notices](loop_transformer/vendor/wan/NOTICES.md) also identify the scheduler and coefficient sources. The checkpoint is available from [MLX Community](https://huggingface.co/mlx-community/Qwen3.5-2B-4bit).

## Private driver state

The local 8081 driver now runs two fixed passes without retaining attention KV. It learns two small, profile-specific weight matrices from consecutive camera observations and bends already passed. Keep .cache and weights local. See [the update rule](loop_transformer/private_weights.py) and [replay procedure](loop_benchmark/README.md).
