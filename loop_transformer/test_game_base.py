"""game/base against Python itself: every answer must be the same to the last bit."""
import hashlib, math, random, struct, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
here = Path(__file__).resolve().parent/'game/base'
r, ask, want = random.Random(5), [], []
def q(line, answer): ask.append(line); want.append(answer)
def number():
    k = r.randrange(7)
    if k == 0: return struct.unpack('<d', struct.pack('<Q', r.getrandbits(64)))[0]
    if k == 1: return round(r.uniform(-1e4, 1e4), r.randrange(8))
    if k == 2: return r.randrange(-10**6, 10**6)/2**r.randrange(12)          # ties when rounded
    if k == 3: return float(r.randrange(-10**17, 10**17))
    return r.uniform(-1, 1)*10**r.uniform(-8, 6)
def good():
    while not math.isfinite(x := number()) or abs(x) > 1e100: pass
    return x
for x in (0., -0., 1e15, 1e16, 1e-4, 1e-5, 123456789012345680., 5e-324, 1.7976931348623157e308, 2.5, .5, 1.5): q(f'repr {x!r}', repr(x)); q(f'whole {x!r}', repr(float(round(x)) if x else x))
for _ in range(60000):
    x = good(); q(f'repr {x!r}', repr(x)); n = r.randrange(0, 11); q(f'round {x!r} {n}', repr(round(x, n)))
for _ in range(20000):
    v = [good() for _ in range(r.randrange(1, 12))]; q('sum '+' '.join(map(repr, v)), repr(sum(v)))
    v = [good() for _ in range(r.randrange(2, 4))]; q('hypot '+' '.join(map(repr, v)), repr(math.hypot(*v)))
    a, m = r.uniform(-1e5, 1e5), r.choice((20832., 360., 2*math.pi, 1., .025, r.uniform(.1, 9))); q(f'mod {a!r} {m!r}', f'{a%m!r} {a//m!r}')
    xs = sorted(r.uniform(-9, 9) for _ in range(6)); ys = [r.uniform(-9, 9) for _ in xs]; a = r.choice((r.uniform(-11, 11), r.choice(xs)))
    q('interp '+' '.join(map(repr, [a]+xs+ys)), repr(float(np.interp(a, xs, ys))))
def draws(x):
    for _ in range(700): x.random()
    a = [repr(x.random()), repr(x.gauss(0, 1)), repr(x.uniform(-3, 7)), repr(x.gauss(2, .3)), repr(x.gauss(0, 1)), str(x.choice(range(400)))]
    return ' '.join(a+[str(x.getrandbits(k)) for k in (5, 32, 40, 64)]+[str(i) for i in x.sample(range(12), 7)+x.sample(range(400), 9)])
for i in range(400):
    b = bytes(r.getrandbits(8) for _ in range(i)); h = b.hex() or '-'
    q('hash '+h, ' '.join([hashlib.sha1(b).hexdigest(), hashlib.sha256(b).hexdigest(), hashlib.sha512(b).hexdigest(), hashlib.blake2b(b, digest_size=8).hexdigest(), hashlib.blake2b(b).hexdigest()]))
    s = r.getrandbits(r.randrange(1, 63))*r.choice((1, -1)); q(f'seed {s}', draws(random.Random(s)))
    t = f'{r.randrange(9999)}:room é{i}'; q('text '+t.encode().hex(), draws(random.Random(t)))
with tempfile.TemporaryDirectory() as d:
    subprocess.run([*(sys.argv[1:] or ['c++']), '-std=c++17', '-O2', '-ffp-contract=off', '-Wall', '-Wextra', str(here/'test_base.cpp'), '-o', d+'/t'], check=True)
    got = subprocess.run([d+'/t'], input='\n'.join(ask)+'\n', text=True, capture_output=True, check=True).stdout.split('\n')[:-1]
bad = [(a, w, g) for a, w, g in zip(ask, want, got) if w != g]
for b in bad[:12]: print(*b, sep='\n  ')
print(f'{len(want)-len(bad)} of {len(want)} the same'); sys.exit(bool(bad) or len(got) != len(want))
