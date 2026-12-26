"""A hand-populated recurrent transformer. All weight definitions live here."""
from pathlib import Path
import re

import mlx.core as mx
import numpy as np

# Each group is one decoder query. Its first entry is the fallback.
GROUPS = {
    "land": {
        "alpine": "mountain mountains alpine peaks alps ridge ranges himalayas fjord rocky crags",
        "dunes": "desert sand sandy dunes dune sahara martian mars arid",
        "islands": "island islands archipelago coast coastal cliffs peninsula cove tropical",
        "hills": "green rolling hills valley fields meadow grass meadows hillsides forest woods",
        "ocean": "ocean open sea seascape beach oceanic",
        "spires": "spires towers alien basalt monoliths pillars canyon volcanic jagged"},
    "water": {
        "lake": "lake lakes pond lagoon reflection reflections mirror lakeside river stillwater",
        "waves": "water surf wave waves tide tides ripples choppy rough swells",
        "dry": "dry land waterless inland dust"},
    "hour": {
        "dusk": "dusk sunset sundown golden amber evening twilight orange fiery",
        "dawn": "sunrise dawn pink rose morning daybreak blush",
        "noon": "sunny daylight noon day blue midday afternoon clear turquoise",
        "night": "night midnight dark nighttime starry nocturnal moonlit starlight",
        "violet": "purple lavender violet neon magenta surreal fantasy cosmic"},
    "orb": {
        "sun": "sun sunshine sunlight sunlit solar",
        "moon": "moon lunar moonlight full",
        "planet": "planet planets rings ringed saturn exoplanet giant",
        "hidden": "sunless overcast hidden"},
    "sky": {"clouds": "clouds cloud cloudy wisps cirrus",
            "stars": "stars galaxy milky cosmos universe space constellations",
            "aurora": "aurora borealis northern lights curtains",
            "empty": "cloudless clear skyless"},
    "cover": {"stone": "stone rock rocks bare barren",
              "snow": "snow ice icy snowy winter snowcapped glaciers frozen glacier frost",
              "gold": "ochre sandstone copper rust terracotta red",
              "moss": "moss grassy emerald lush verdant spring summer green"},
    "haze": {"mist": "mist hazy haze misty soft",
             "fog": "fog foggy dense dreamlike muted ethereal",
             "crisp": "sharp vivid crisp contrast saturated"},
    "motion": {"forward": "fly push forward dolly gliding approach flyover zoom",
               "left": "left west", "right": "right east", "rise": "up rise rising ascend ascending",
               "fixed": "fixed stationary static tripod"},
    "speed": {"slow": "slow calm peaceful tranquil quiet gentle still",
              "fast": "fast quick dramatic rapid rush storm stormy"},
    "position": {"west": "westward western", "east": "eastern eastward", "middle": "center central centered symmetric"},
    "lens": {"normal": "normal", "wide": "wide panorama panoramic expansive", "close": "close telephoto narrow"},
    "style": {"painted": "painted painting realistic textured", "toon": "cartoon anime cel illustration illustrated vector animated"},
    "subject": {"empty_scene": "uninhabited", "balloon": "balloon ballooning airship fox pilot"},
    "weather": {"fair": "fair", "flurries": "snowing snowfall flakes blizzard flurries",
                "rain": "rain rainy rainstorm rainfall raining drizzle"},
}
# Source tag -> target tag. Direct prompt evidence always wins.
LINKS = {
    "dunes": ["dry", "gold"], "hills": ["moss"], "ocean": ["waves"],
    "moon": ["night"], "planet": ["violet"], "aurora": ["night"],
    "stars": ["night"], "night": ["moon", "stars"], "violet": ["stars"],
    "flurries": ["snow", "fog"], "rain": ["fog", "waves", "hidden"],
    "balloon": ["toon"], "snow": ["alpine"], "fast": ["waves"],
}
TAGS = [t for group in GROUPS.values() for t in group]
INDEX = {t: i for i, t in enumerate(TAGS)}
WORDS = sorted({w for g in GROUPS.values() for words in g.values() for w in words.split()})
WORD_ID = {w: i for i, w in enumerate(WORDS)}
WEIGHTS = Path(__file__).with_name("handset.safetensors")


def build_weights():
    n, d = len(GROUPS), len(TAGS)
    # Prompt embeddings are multi-hot concept vectors. No corpus or optimizer.
    embeddings = np.zeros((len(WORDS), d), np.float32)
    select = np.zeros((n, d), np.float32)
    fallback = np.zeros_like(select)
    for i, group in enumerate(GROUPS.values()):
        fallback[i, INDEX[next(iter(group))]] = 0.08
        for tag, words in group.items():
            select[i, INDEX[tag]] = 1
            for word in words.split():
                embeddings[WORD_ID[word], INDEX[tag]] = 1
    # Recurrent attention projects each slot's content to other slots' concepts.
    transfer = np.zeros((d, d), np.float32)
    for tag, targets in LINKS.items():
        for target in targets:
            transfer[INDEX[tag], INDEX[target]] = 1
    # The position-wise MLP implements clamp(x,0,1) via two ReLU units per channel.
    eye = np.eye(d, dtype=np.float32)
    return {k: mx.array(v) for k, v in {
        "embed": embeddings, "slot_q": select, "prompt_k": eye * 48,
        "prompt_v": eye, "context_k": transfer * 18, "context_v": transfer * 0.67,
        "ff_up": np.hstack([eye, eye]), "ff_bias": np.repeat([0., -1.], d).astype(np.float32),
        "ff_down": np.vstack([eye, -eye]), "fallback": fallback,
    }.items()}


def attend(q, k, v):
    # Temperature is folded into the key weights.
    return mx.softmax(q @ k.T, axis=-1) @ v


class LoopTransformer:
    def __init__(self, rebuild=False):
        if not mx.metal.is_available():
            raise RuntimeError("This model requires a Metal GPU")
        mx.set_default_device(mx.gpu)
        if rebuild or not WEIGHTS.exists():
            mx.save_safetensors(str(WEIGHTS), build_weights())
        self.w = mx.load(str(WEIGHTS))
        self.params = sum(a.size for a in self.w.values())

    def encode(self, prompt, passes=4):
        if not 1 <= passes <= 12:
            raise ValueError("Use 1 to 12 passes")
        words = re.findall(r"[a-z]+", prompt.lower())
        seen = [w for w in words if w in WORD_ID]
        if not seen:
            raise ValueError("No known scene terms. Try --vocab for the supported concepts.")
        w = self.w
        tokens = w["embed"][mx.array([WORD_ID[word] for word in seen])]
        q = w["slot_q"]
        # A null token attracts a query when no prompt token matches the slot.
        keys = mx.concatenate([tokens @ w["prompt_k"], 20 * (q / q.sum(axis=1, keepdims=True)).sum(axis=0, keepdims=True)])
        vals = mx.concatenate([tokens @ w["prompt_v"], mx.zeros((1, len(TAGS)))])
        # Give later prompt evidence the tie-break for repeated attributes.
        keys = keys + mx.arange(keys.shape[0])[:, None] * (1.0 / keys.shape[0])
        observed = attend(q, keys, vals) * q
        x = mx.zeros_like(q)
        trace = []
        for _ in range(passes):
            proposal = attend(q, x @ w["context_k"], x @ w["context_v"])
            # Mask unrelated categories, then clamp and keep the stronger evidence.
            h = q * mx.where(observed.sum(axis=1, keepdims=True) > .01, observed, proposal)
            x = mx.maximum(h @ w["ff_up"] + w["ff_bias"], 0) @ w["ff_down"]
            trace.append(mx.argmax(x + w["fallback"], axis=1))
        ids = mx.stack(trace).tolist()
        plans = [dict(zip(GROUPS, [TAGS[i] for i in row])) for row in ids]
        return plans[-1], seen, plans
