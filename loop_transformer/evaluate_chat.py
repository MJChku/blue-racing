"""Score autoregressive byte predictions on the historical recall prompts."""
from pathlib import Path
import json
import random
import mlx.core as mx

from chat_model import ChatModel, encode
from direct import Direct

AUDIT = Path(__file__).resolve().parent / "audit"


def trials():
    rng = random.Random(683007)
    for k in range(12):
        ids = ["s"+str(i) for i in rng.sample(range(100,999), 9)]
        permutation = rng.sample(range(3), 3)
        lines = []
        for i in range(0, 9, 3):
            triple = ids[i:i+3]
            answer = " " + "/".join(triple[j] for j in permutation)
            lines.append(" ".join(triple)+" =>"+(answer if i < 6 else ""))
        yield "permutation", "\n".join(lines), answer
    for k in range(4):
        a,b,c,d,x,y = ["v"+str(i) for i in rng.sample(range(100,999), 6)]
        op = rng.choice(("~", "!", "&", "^"))
        yield "substitution", (f"{a} {b} : assign {a} = {op}{b};\n"
                               f"{c} {d} : assign {c} = {op}{d};\n"
                               f"{x} {y} :"), f" assign {x} = {op}{y};"
    for k in range(4):
        a,b = rng.sample(range(10000,99999), 2)
        yield "recall", f"Signal A has label n{a}.\nSignal B has label n{b}.\nSignal A has label", f" n{a}."


def evaluate(model):
    results = []
    for kind, prompt, target in trials():
        args = encode([{"role":"user", "content":prompt}])
        answer = bytes(model.generate(*args, 32, 0, 0)).decode(errors="replace")
        results.append(dict(task=kind, prompt=prompt, expected=target, output=answer, exact=answer==target))
    return dict(exact=sum(r["exact"] for r in results), count=len(results), trials=results)


if __name__ == "__main__":
    model = ChatModel("7b")
    print(json.dumps(evaluate(model), indent=2))
