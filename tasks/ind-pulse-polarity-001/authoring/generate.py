from pathlib import Path
import numpy as np, json, sys

A = np.load(sys.argv[1] + ".npy")
grid = [10, 20, 40, 80, 160, 320]
rng = np.random.default_rng(105836)
threshold = float(sys.argv[2])
compare = A.min(-1)
ix = np.arange(318)
ok = (compare > threshold) & (compare < threshold * 6)
weight = abs(np.log(np.maximum(compare, 0.1) / threshold)) + rng.uniform(
    0, 0.35, compare.shape
)
k = np.where(ok, weight, np.inf).reshape(318, -1).argmin(1)
j = k // len(grid)
sz = np.array(grid)[k % len(grid)]
active = ok.any((1, 2)) & (ix % 4 != 0)
j[~active] = 0
sz[~active] = 0
v = rng.choice([-1, 1], len(ix))
v[~active] = 0
z = np.load("state.npz")
q = np.vstack([z[c + "_joints"] for c in "ABCDEF"])
n = np.rint(q * 1.0e6).astype(int)
n[ix, j] += sz * v
p = np.stack([(j + 1) * active, sz], axis=1)


def write(t, x):
    Path(t + ".json").write_text(
        json.dumps({c: b.tolist() for c, b in zip("ABCDEF", np.split(x, 6))}) + "\n"
    )


write("public/encoder", n)
write("public/pulse", p)
write("key", v)
print(
    "count",
    active.sum(),
    "by axis",
    np.bincount(p[:, 0]),
    "levels",
    np.unique(sz, return_counts=True),
)
