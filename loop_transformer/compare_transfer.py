"""Compare the donor and its converted checkpoint using identical chat inference."""
import json
from pathlib import Path
import mlx.core as mx

from transfer_qwen_loop import SOURCE
from transferred_chat import TransferredChat


def compare():
    model = TransferredChat()
    report = {}
    prompts = ["hi", "17+8. Reply with just the number.",
               "Translate into Chinese. Return only the translation.\nThe pencil is on the table.",
               "用一句话解释为什么下雨。"]
    for label in ("loop", "donor"):
        if label == "donor":
            del model.w
            mx.clear_cache()
            model.w = mx.load(str(SOURCE / "model.safetensors"))
            model.schedule = list(range(28))
        rows = []
        for text in prompts:
            args = model.encode([dict(role="user", content=text)])
            tokens = list(model.generate(*args, 64, 0, 0))
            answer = b"".join(map(model.token_bytes, tokens)).decode(errors="replace")
            rows.append(dict(prompt=text, reply=answer, token_ids=tokens))
            print(label, text, repr(answer), flush=True)
        report[label] = rows
    path = Path(__file__).resolve().parent.parent / 'loop_benchmark/qwen25-loop-donor-comparison.json'
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    compare()
