"""Generate a scene from scratch using only the local hand-set model."""
import argparse
import json
from pathlib import Path
import time

from PIL import Image
import mlx.core as mx

from loop import GROUPS, LoopTransformer, WEIGHTS
from media import save_frames
from visual import Renderer

DEFAULT = "A cartoon fox pilot in a balloon floating over snowy mountains and a lake at sunrise"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?", default=DEFAULT)
    parser.add_argument("--vocab", action="store_true")
    parser.add_argument("--rebuild", action="store_true", help="Repopulate the checkpoint from Python")
    parser.add_argument("--mode", choices=["text", "image", "video", "all"], default="all")
    parser.add_argument("--loops", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--seconds", type=float, default=6)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--height", type=int, choices=[360, 540, 720, 1080], default=720)
    parser.add_argument("--source", type=Path, help="Use a local UTF-8 text as the memory for word continuation")
    parser.add_argument("--tokens", type=int, default=64)
    parser.add_argument("--out", type=Path, default=Path("outputs"))
    args = parser.parse_args()
    if args.vocab:
        print(json.dumps(GROUPS, indent=2))
        return
    if args.seed < 0 or not 1 <= args.fps <= 60 or not 1 <= args.seconds <= 300:
        parser.error("Provide a non-negative seed, 1–60 fps and 1–300 seconds")
    start = time.perf_counter()
    model = LoopTransformer(rebuild=args.rebuild)
    if args.source:
        if args.mode != "text":
            parser.error("Use --source with --mode text")
        from language import continue_text
        try:
            text = continue_text(args.source.read_text(), args.prompt, args.tokens, args.seed)
        except ValueError as err:
            parser.error(str(err))
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "text.txt").write_text(text+"\n")
        print(text)
        return
    try:
        plan, seen, trace = model.encode(args.prompt, args.loops)
    except ValueError as err:
        parser.error(str(err))
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    info = dict(prompt=args.prompt, seed=args.seed, matched=seen, plan=plan, passes=trace,
                device=mx.device_info()["device_name"], backend=str(mx.default_device()),
                parameter_count=model.params, weight_bytes=WEIGHTS.stat().st_size)
    print(plan, flush=True)
    if args.mode in ("text", "all"):
        from language import poem
        text = poem(plan, args.seed)
        print(text, flush=True)
        (out / "text.txt").write_text(text+"\n")
        info["text"] = text
    if args.mode != "text":
        render = Renderer(plan, args.seed)
        w, h = args.height * 16 // 9, args.height
        if args.mode == "image":
            Image.fromarray(render.frame(w, h, 0)).save(out / "image.png")
        else:
            count = round(args.seconds * args.fps)
            frames = (render.frame(w, h, i/args.fps) for i in range(count))
            info["video"] = save_frames(frames, out, args.fps)
            print(info["video"])
    info["total_seconds"] = round(time.perf_counter() - start, 3)
    info["peak_mlx_bytes"] = mx.get_peak_memory()
    print("Total including verification", info["total_seconds"])
    (out / "run.json").write_text(json.dumps(info, indent=2, ensure_ascii=False)+"\n")


if __name__ == "__main__":
    main()
