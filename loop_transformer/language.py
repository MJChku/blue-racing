"""Two training-free text decoders. One describes scenes. One uses a supplied text as memory."""
import re
import mlx.core as mx
import numpy as np


LAND = {
    "alpine": ("the high passes", "the last ridge", "the mountain road"),
    "dunes": ("the amber dunes", "a fold in the sand", "the empty salt road"),
    "hills": ("the rolling hills", "a patchwork of fields", "the far meadow"),
    "ocean": ("the open sea", "the long horizon", "the edge of the world"),
    "islands": ("the scattered islands", "the last headland", "the outer reef"),
    "spires": ("the stone pillars", "the broken towers", "the basalt cliffs"),
}
LIGHT = {
    "dusk": ("the last light", "a ribbon of amber", "the evening sun"),
    "dawn": ("the first light", "a thread of rose", "the new sun"),
    "noon": ("the white sun", "a blade of light", "the glare of noon"),
    "night": ("a spill of silver", "a blue glimmer", "the pale moon"),
    "violet": ("a violet glow", "a seam of purple", "the lilac sky"),
}
SURFACE = {
    "lake": ("the lake keeps a second sky", "the lake turns over in its sleep",
             "a ripple folds the mountains into paper"),
    "waves": ("each wave erases the one before", "the water breaks into scales",
              "the tide unravels a white thread"),
    "dry": ("the wind writes in the dust", "the sand slips through its own shadow",
            "the ground holds the day's warmth"),
}


def poem(plan, seed):
    """Stochastic, slot-conditioned verse with a small hand-authored grammar."""
    rng = np.random.default_rng(seed)
    pick = rng.choice
    place = pick(LAND[plan["land"]])
    light = pick(LIGHT[plan["hour"]])
    if plan["orb"] == "planet":
        light = "a ring of distant fire"
    if plan["sky"] == "aurora":
        light = "a curtain of green"
    if plan["orb"] == "hidden":
        light = "a thinning of the grey"
    turn = pick(("spills over", "finds", "brushes", "slips past"))
    below = pick(SURFACE[plan["water"]])
    if plan["subject"] == "balloon":
        subject = pick(("the fox", "the pilot", "a fox in a wicker basket"))
        action = pick(("leans out to count the birds", "checks the knot once more",
                       "lets go of the map", "tucks the compass in a pocket"))
        end = pick(("the wind knows the way", "the map is all sky now",
                    "a red scarf points home", "the birds have flown this route before"))
    else:
        subject = pick(("I", "a traveler", "someone on the far side"))
        action = pick(("wait", "listen", "pause"))
        if subject != "I":
            action += "s"
        end = pick(("the wind changes its mind", "a single feather turns in the air",
                    "the silence has room for two", "the sky is already somewhere else"))
    if plan["weather"] != "fair":
        below = "the rain erases the distance" if plan["weather"] == "rain" else "snow softens every edge"
    return f"{light.capitalize()} {turn} {place}.\n{below.capitalize()}.\n{subject.capitalize()} {action}.\n{end.capitalize()}."


def continue_text(source, prefix, count, seed):
    """In-context copy attention over arbitrary words. No updates to any weights.

    Each query compares the most recent eight tokens against every preceding
    window in source. An attended position supplies the following token.
    """
    tokenize = lambda s: re.findall(r"\w+(?:[’'-]\w+)*|[^\w\s]", s)
    tokens = tokenize(source)
    context = tokenize(prefix)
    if len(tokens) < 2 or not context or not 1 <= count <= 2048:
        raise ValueError("Need a source, a starting phrase and 1–2048 output tokens")
    vocab = {word.lower(): i for i, word in enumerate(tokens)}
    ids = mx.array([-1] * 8 + [vocab[w.lower()] for w in tokens])
    keys = mx.stack([ids[j:j+len(tokens)] for j in range(8)], axis=1)
    # Recency-weighted exact token similarities. No bigram table is fitted.
    weights = mx.array([.15, .25, .4, .65, 1., 1.7, 3.5, 12.])
    mx.random.seed(seed)
    mx.eval(keys)
    for _ in range(count):
        q = mx.array(([-2]*8 + [vocab.get(w.lower(), -2) for w in context[-8:]])[-8:])
        scores = (keys == q).astype(mx.float32) @ weights
        if not (keys[:, -1] == q[-1]).any().item():
            if len(context) == len(tokenize(prefix)):
                raise ValueError("End the prefix with a word that occurs before the end of the source")
            break
        scores = mx.where(keys[:, -1] == q[-1], scores, -1e9)
        idx = mx.random.categorical(scores).item()
        context.append(tokens[idx])
    return re.sub(r"\s+([.,!?:;%])", r"\1", " ".join(context))
