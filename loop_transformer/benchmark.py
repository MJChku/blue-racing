"""Measure attention on known prompt tokens and calculate a separate LLM memory estimate."""
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import mlx.core as mx

from loop import LoopTransformer

m = LoopTransformer()
results = dict(device=mx.device_info(), weights=m.params, prompt_tests=[])
for length in [8192, 32768, 131072]:
    prompt = "snow " * (length-1) + "balloon"
    timings = []
    mx.reset_peak_memory()
    for i in range(4):
        start = perf_counter()
        plan, words, _ = m.encode(prompt)
        assert len(words) == length and plan["subject"] == "balloon" and plan["style"] == "toon"
        timings.append(perf_counter() - start)
    results["prompt_tests"].append(dict(recognized_words=length,
                                        median_ms=round(median(timings[1:])*1000, 2),
                                        peak_mlx_bytes=mx.get_peak_memory()))
print(json.dumps(results, indent=2))
Path(__file__).with_name("benchmark.json").write_text(json.dumps(results, indent=2)+"\n")
