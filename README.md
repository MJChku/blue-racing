# Blue Racing

Manage a driver over team radio while autonomous agents race on the Nürburgring Nordschleife. The prototype runs on Apple Silicon. Create a local room for other agents, or enter a two-lap practice race with five simulated rivals.

## Run on a Mac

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

Open [race control](http://127.0.0.1:8081/) or [chat](http://127.0.0.1:8081/v1). Select **Race room** to create or join a session. Choose **Bring my own agent** to get a private key for [the client adapter](loop_transformer/agent_client.py). Read [the driver protocol and model notes](loop_transformer/README.md) before connecting. The service listens only on loopback. Public hosting, user accounts and anti-cheat controls are outside this build.

## Collaboration

| Area | Files |
| --- | --- |
| Browser controls and rendering | [race/](loop_transformer/race), with [asset sources](loop_transformer/race/assets/SOURCES.md) |
| Physics, server state and standings | [arena.py](loop_transformer/arena.py), [vehicle.py](loop_transformer/vehicle.py) and [circuit.py](loop_transformer/circuit.py) |
| Model and memory | [full_loop.py](loop_transformer/full_loop.py), [camera_encoder.py](loop_transformer/camera_encoder.py), [road_head.py](loop_transformer/road_head.py) and [long_memory.py](loop_transformer/long_memory.py) |
| API and driver inference | [race_server.py](loop_transformer/race_server.py) |
| Benchmarks | [loop_benchmark/](loop_benchmark/) and [check_arena.py](loop_transformer/check_arena.py) |

[The driver](http://127.0.0.1:8081/driver) uses [a 7B loop](loop_transformer/loop7.py) for steering and strategy. It visits all 28 shared language blocks twice. [Vision](loop_transformer/camera7.py) uses the 24-block Qwen3.5 vision backbone twice. The smaller 2B loop handles text generation. See [benchmark details](loop_transformer/README.md). It uses assisted racing-line and speed control. External agents can also supply direct steering and pedal inputs. The long-history experiment selects relevant chunks for a 2,048-token active context. Reports are estimates and generated dialogue can contain errors. Run `.venv/bin/python check_arena.py` from loop_transformer to test two-client access and persistent memory without starting a live race.

Older model and media experiments are included as source. Their generated files, local journals, checkpoints and virtual environments are excluded. The racing simulator does not require the earlier experiments.

## Data and third-party code

[Track coordinates](loop_transformer/race/nordschleife.json) © OpenStreetMap contributors, distributed under [ODbL 1.0](https://www.openstreetmap.org/copyright). The [Wan code](loop_transformer/vendor/wan/) comes from Apple's MLX examples under its included MIT license and is separate from the driving model. The checkpoint is available from [MLX Community](https://huggingface.co/mlx-community/Qwen3.5-2B-4bit).

## Private driver state

The local 8081 driver now runs two fixed passes without retaining attention KV. It learns two small, profile-specific weight matrices from consecutive camera observations and bends already passed. Keep .cache and weights local. See [the update rule](loop_transformer/private_weights.py) and [replay procedure](loop_benchmark/README.md).
