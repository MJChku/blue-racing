"""Validate attribute provenance, not open-world visual understanding."""
import json
from pathlib import Path

import mlx.core as mx

from inheritance import FACTS, TRAITS, PARTS, resolve


def expected(name,slot):
    while slot not in FACTS[name][1]:
        name=FACTS[name][0]
    return FACTS[name][1][slot],name


def main():
    mx.set_default_device(mx.gpu)
    names=[k for k in FACTS if not k.startswith('@')]
    totals={}
    for passes in range(7):
        result=resolve(names,passes)
        totals[passes]=sum(len(v) for v,_ in result)
    assert totals[6]==len(TRAITS)*len(names)
    combos=0
    changes=0
    exact=0
    for base in names:
        transfers=[{k:other for k in slots} for other in names if other!=base
                   for slots in set(PARTS.values())]
        result=resolve([base]*len(transfers),overrides=transfers)
        for change,(values,origins) in zip(transfers,result):
            combos+=1
            if any(expected(base,k)[0]!=values[k] for k in TRAITS):
                changes+=1
            exact+=int(all(expected(change.get(k,base),k)==(values[k],origins[k])
                           for k in TRAITS))
    assert combos==exact
    report=dict(backend=mx.device_info()['device_name'],known_animals=len(names),
                trait_slots=len(TRAITS),resolved_by_pass=totals,combinations=combos,
                changed_at_least_one_value=changes,exact_matches_to_parent_traversal=exact,
                scope="Consistency with hand-set facts. No recognition accuracy is inferred.")
    print(report)
    Path(__file__).with_name('audit').mkdir(exist_ok=True)
    Path(__file__).with_name('audit').joinpath('inheritance.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
