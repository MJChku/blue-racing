"""Bind counts and 2D relations, then solve constraints independently of object class."""
import re

from spatial import centers

NUMBERS = {w:i for i,w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split())}
NUMBERS.update(no=0, without=0, both=2)
RELATIONS = {"above": (0,-1), "below": (0,1), "under": (0,1), "beneath":(0,1),
             "leftof":(-1,0), "rightof":(1,0)}
PLURAL = {"women":"woman", "men":"man", "girls":"girl", "boys":"boy",
          "boats":"boat", "sailboats":"sailboat", "ships":"ship", "ladies":"lady",
          "people":"person", "persons":"person"}
DEFAULTS = {"birds":6, "seagulls":6, "gulls":6, "flock":6, "trees":7, "pines":7,
            "palms":2, "sailboats":2, "boats":2, "ships":2}
DEFAULTS.update({w:2 for w in PLURAL})


def tokenize(text):
    text=re.sub(r'\b(left|right)\s+of\b',r'\1of',text.lower())
    return re.findall(r'#[0-9a-f]{6}\b|[a-z]+|[0-9]+',text)


def groups(words, mentions):
    """Return (word index, kind, quantity) and directed edges between consecutive phrases."""
    nodes, edges, used = [], [], set()
    last = -1
    for pos, kind in mentions:
        count = DEFAULTS.get(words[pos], 1)
        for k in range(last+1,pos):
            w = words[k]
            if w in NUMBERS or w.isdecimal():
                count = int(w) if w.isdecimal() else NUMBERS[w]
                used.add(k)
            if last>=0 and w in RELATIONS:
                edges.append((len(nodes)-1, len(nodes), RELATIONS[w]))
                used.add(k)
        nodes.append((pos,kind,count))
        last = pos
    if sum(n[2] for n in nodes)>24:
        raise ValueError("The illustrated renderer supports up to 24 items per frame.")
    return nodes, edges, used


def instances(nodes, edges):
    """Positions for related groups, with padding to preserve their ordering."""
    anchor = centers(nodes, edges)
    result=[]
    for i,(pos,kind,count) in enumerate(nodes):
        for index in range(count):
            item=dict(kind=kind, word=pos, index=index, count=count)
            if i in anchor:
                x,y=anchor[i]
                horizontal=any(d[0] and i in (a,b) for a,b,d in edges)
                spread=(index+.5)/count-.5
                item['center']=[x+spread*(.26 if horizontal else .78), y]
                item['scale']=min(.50, (1.35 if horizontal else 3.7)/count)
            result.append(item)
    return result
