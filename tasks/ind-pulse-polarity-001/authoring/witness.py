from solve import *
from pathlib import Path

K = np.load("features.npz")["K"]
k = 53
J, i, a = edges(raw, K)
D = design(J, i, a, K)
lo, hi, w = samples(i, a)
ok = (i == k) & (w > 0.03) & (np.minimum(abs(lo), abs(hi)) < 0.5)
D = D[ok]
a = a[ok]
lo = lo[ok]
hi = hi[ok]
w = w[ok]
d = D[:, ch[k] - 1] * a[:, 4] * amp[k] * 1e-6
l = cost(lo, hi, w, d, 0.002) - cost(lo, hi, w, -d, 0.002)
print(
    "candidate counts",
    len(l),
    "sum",
    l.sum(),
    "positive",
    l[l > 0].sum(),
    "negative",
    l[l < 0].sum(),
)
ind = np.argsort(-abs(l))
for ix in ind[:12]:
    print(
        np.round(a[ix, [0, 1, 3, 4, 6]], 2),
        np.round([lo[ix], hi[ix], -d[ix], d[ix], l[ix]], 5),
    )
import arm


def direct(sign, snapping):
    q = raw[k : k + 1].copy()
    q[0, ch[k] - 1] -= sign * amp[k] * 1e-6
    original = arm.rend
    if snapping:
        arm.rend = ct.CDLL("./render.so").render_snap
    _, _, b = edges(q, K)
    arm.rend = original
    lookup = lambda r: (r[1], r[3], r[4], r[6], r[8])
    hits = {lookup(row): row[0] for row in b}
    return np.array([(hits.get(lookup(row), np.nan) - row[0]) * row[4] for row in a])


for snapping in [False, True]:
    plus = direct(1, snapping)
    minus = direct(-1, snapping)
    z = np.isfinite(plus + minus) & (np.maximum(abs(plus), abs(minus)) < 0.5)
    v = cost(lo, hi, w, minus, 0.002) - cost(lo, hi, w, plus, 0.002)
    print(
        "B0 snapped",
        snapping,
        "common contour samples",
        z.sum(),
        "gap",
        v[z].sum(),
        "leaving any one sample out",
        v[z].sum() - v[z].max(),
    )
    assert v[z].sum() > v[z].max()
records = []
for ix in ind:
    x, y, _, flip, sg, *extra = a[ix].tolist()
    r = int(round(x))
    y = int(y)
    patch = G[k, r - 3 : r + 3, y] if flip else G[k, y, r - 3 : r + 3]
    records.append(
        dict(
            x=y + 0.5 if flip else x,
            y=x if flip else y + 0.5,
            vertical=bool(flip),
            raw=patch.tolist(),
            lo=float(lo[ix]),
            hi=float(hi[ix]),
            plus=float(-d[ix]),
            minus=float(d[ix]),
            delta=float(l[ix]),
        )
    )
Path("witness.json").write_text(json.dumps(records) + chr(10))
