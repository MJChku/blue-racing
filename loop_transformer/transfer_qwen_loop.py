"""Transfer quantized Qwen2.5 weights into a partially weight-tied decoder."""
import json
import tempfile
from pathlib import Path
import shutil

import mlx.core as mx

ROOT = Path(__file__).resolve().parent / "weights"
SOURCE = ROOT / "donors" / "qwen25-7b"
TARGET = ROOT / "qwen25-loop"
REVISION = "c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed"
PAIRS = (10, 15, 19, 23)
MIX = 0.125


def blend(left, right):
    return ((1 - MIX) * left.astype(mx.float32) + MIX * right.astype(mx.float32)).astype(left.dtype)


def convert():
    if TARGET.exists():
        raise FileExistsError(TARGET)
    config = json.loads((SOURCE / "config.json").read_text())
    assert config["num_hidden_layers"] == 28 and config["quantization"] == {"group_size":64,"bits":4}
    tensors = mx.load(str(SOURCE / "model.safetensors"))
    result = {k:v for k,v in tensors.items() if ".layers." not in k}
    schedule = []
    changed = []
    for i in range(28):
        if i-1 in PAIRS:
            schedule.append(i-1)
            continue
        schedule.append(i)
        prefix = f"model.layers.{i}."
        for key, value in tensors.items():
            if not key.startswith(prefix):
                continue
            if i not in PAIRS:
                result[key] = value
                continue
            nxt = key.replace(prefix, f"model.layers.{i+1}.", 1)
            if key.endswith((".scales",".biases")):
                continue
            if value.dtype == mx.uint32:
                outputs = []
                for start in range(0, value.shape[0], 512):
                    block = slice(start, start+512)
                    matrices = []
                    for k in (key,nxt):
                        names = [k.removesuffix("weight")+s for s in ("weight","scales","biases")]
                        matrices.append(mx.dequantize(*(tensors[n][block] for n in names),group_size=64,bits=4))
                    quant = mx.quantize(blend(*matrices),group_size=64,bits=4)
                    mx.eval(quant)
                    outputs.append(quant)
                for j,s in enumerate(("weight","scales","biases")):
                    result[key.removesuffix("weight")+s] = mx.concatenate([out[j] for out in outputs])
                changed.append(key)
            else:
                result[key] = blend(value,tensors[nxt])
            mx.eval(result[key])
    assert len(set(schedule))==24 and len(changed)==28
    assert all(not mx.array_equal(result[k], tensors[k]).item() for k in changed)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        dest=Path(tmp)/"checkpoint"
        dest.mkdir()
        for name in ["config.json","tokenizer.json","tokenizer_config.json"]:
            shutil.copyfile(SOURCE/name,dest/name)
        mx.save_safetensors(str(dest/"model.safetensors"),result)
        recovered=mx.load(str(dest/"model.safetensors"))
        assert result.keys()==recovered.keys() and all(mx.array_equal(result[k],recovered[k]).item() for k in result)
        count=sum(v.size*(8 if v.dtype==mx.uint32 else 1) for k,v in result.items() if not k.endswith((".scales",".biases")))
        manifest=dict(source="mlx-community/Qwen2.5-7B-Instruct-4bit",revision=REVISION,
                      schedule=schedule,shared_pairs=list(PAIRS),second_layer_fraction=MIX,
                      distinct_parameters=count,changed_packed_matrices=changed)
        (dest/"loop.json").write_text(json.dumps(manifest,indent=2))
        dest.rename(TARGET)
    print(count, TARGET, flush=True)


if __name__=="__main__":
    convert()
