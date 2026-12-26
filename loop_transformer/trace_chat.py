"""Print the model's greedy byte choices for a fresh conversation on Metal."""
import argparse
import json

import mlx.core as mx
import numpy as np

from chat_model import ChatModel, EOS, encode
from tokenizer import MAX_TOKENS

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt")
    parser.add_argument("--tokens", type=int, default=12)
    options = parser.parse_args()
    ids, _ = encode([dict(role="user", content=options.prompt)])
    if not 1 <= options.tokens <= MAX_TOKENS - len(ids):
        parser.error("Requested output exceeds the available context")
    model = ChatModel("7b")
    print(model.version, mx.device_info()["device_name"])
    cache = {}
    output = bytearray()
    for step in range(options.tokens):
        scores = np.asarray(model.logits(ids, cache))
        token = int(scores.argmax())
        print(f"{step+1:3}  id={token:3}  logit={scores[token]:.5f}")
        if token == EOS:
            break
        output.append(token)
        ids = [token]
    print("Hex", output.hex(" "))
    print("Text", json.dumps(output.decode(errors="replace"), ensure_ascii=False))
