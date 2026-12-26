"""Compare recurrence depths with the same inputs and weights. No fitting."""
from pathlib import Path
import json
import numpy as np
import mlx.core as mx
from spatial import ranks, weights


def evaluate():
    mx.set_default_device(mx.gpu)
    results=[]
    for n in (4,8,16,24):
        for steps in (1,2,4,n-1):
            # Reuse the same 20 label permutations at each recurrent depth.
            perm=np.random.default_rng(625+n)
            correct=total=passed=0
            for i in range(20):
                order=perm.permutation(n).tolist()
                d=((1,0),(0,1),(-1,0),(0,-1))[i%4]
                edges=[(a,b,d) for a,b in zip(order,order[1:])]
                r=np.array(ranks(n,edges,steps))[order] @ np.array(d)
                comparisons=[r[a]>r[b]+.01 for a in range(n) for b in range(a+1,n)]
                correct+=int(sum(comparisons))
                total+=len(comparisons)
                passed+=int(all(comparisons))
            results.append(dict(groups=n,passes=steps,correct=correct,total=total,
                                exact_chains=passed,chains=20))
    report=dict(device=mx.device_info()['device_name'],handset_values=sum(a.size for a in weights().values()),
                scope="Axis-aligned linear chains on parsed edges. Not a test of image or language understanding.",
                results=results)
    out=Path(__file__).with_name('audit')
    out.mkdir(exist_ok=True)
    (out/'spatial.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    evaluate()
