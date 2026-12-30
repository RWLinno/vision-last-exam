"""Recover Duet from the released assets. No access to simulator state."""

import argparse
import ctypes as c
import itertools
import json
import os
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import cv2
import numpy as np


def F(a):
    return np.ascontiguousarray(a, "f")


def initialize(assets, scratch, anchors=None):
    global root, out, cloud, units, rig, names, label, paint
    cv2.setNumThreads(1)
    root, out, paint = assets, scratch, anchors

    def read(name):
        return json.loads((root / (name + ".json")).read_text())

    cloud = F(read("shape"))
    units = read("sensors")
    rig = read("optics")
    names = list(units)
    label = sorted(rig)


# Coarse rotation search with a projected support function
def edges(a):
    raw = rig[a]
    K = F(raw["K"])
    B = F(raw["B"])
    p = F(raw["c"])
    cap = cv2.VideoCapture(str(root / (a + ".mp4")))
    ed = []
    for t in range(48):
        ok, z = cap.read()
        assert ok
        gray = cv2.cvtColor(z, cv2.COLOR_BGR2GRAY)
        edge = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0.65), 40, 96, L2gradient=True)
        d = cv2.distanceTransform(255 - edge, cv2.DIST_L2, 5)
        ed.append(np.rint(255 / (1 + (d / 1.65) ** 2)).astype("u1"))
    cap.release()
    return F(K @ B), F(p @ K.T), np.stack(ed)


def geometry(w):
    y, x = np.mgrid[-1.0 : 1.0 : 1j * w, -1.0 : 1.0 : 1j * w]
    z = np.maximum(0.0, 1 - abs(x) - abs(y))
    vec = F(np.vstack([np.stack([x, y, v], axis=2).reshape(-1, 3) for v in (z, -z)]))
    return F(
        np.vstack(
            [cloud[(part @ cloud.T).argmax(axis=1)] for part in np.array_split(vec, 96)]
        )
    )


def grid(n):
    # Low-discrepancy quaternions over rotations
    i = np.arange(n, dtype="d") + 0.5
    v = i / n
    t = 2 * np.pi * (i * np.sqrt(2) % 1)
    u = 2 * np.pi * (i * np.sqrt(3) % 1)
    w, x, y, z = (
        np.sqrt(v) * np.cos(t),
        np.sqrt(v) * np.sin(t),
        np.sqrt(1 - v) * np.cos(u),
        np.sqrt(1 - v) * np.sin(u),
    )
    m = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )
    return F(np.concatenate([np.eye(3)[None], m.transpose(2, 0, 1)]))


def scan(n):
    src = Path(__file__).with_name("orient.cpp")
    subprocess.run(
        [
            "c++",
            "-std=c++17",
            "-O3",
            "-pthread",
            "-fPIC",
            "-shared",
            str(src),
            "-o",
            str(out / "scan.so"),
        ],
        check=True,
    )
    lib = c.CDLL(str((out / "scan.so").resolve()))
    fn = lib.scan
    ptr = c.c_void_p
    num = c.c_int
    fn.argtypes = [ptr, num, ptr, ptr, ptr, num, ptr, ptr, num, num, ptr, num]
    fn.restype = None
    w = 97
    table = geometry(w)
    m = 28
    angles = np.pi * 2 * (np.arange(m) + 0.31) / m
    vec = F(np.stack([np.cos(angles), np.sin(angles), angles * 0], 1))

    rot = grid(n)
    for a in label:
        tic = time.time()
        p, q, I = edges(a)
        z = np.zeros((48, len(rot)), "f")
        fn(
            table.ctypes.data,
            w,
            p.ctypes.data,
            q.ctypes.data,
            vec.ctypes.data,
            m,
            I.ctypes.data,
            rot.ctypes.data,
            len(rot),
            48,
            z.ctypes.data,
            4,
        )
        ind = np.argpartition(-z, 192, axis=1)[:, :192]
        r = rot[ind]
        np.savez(out / (a + ".npz"), R=r, s=np.take_along_axis(z, ind, 1))
        print(a, round(time.time() - tic, 2), flush=True)


# Dynamic programming over rotation candidates
def nearest(a):
    u, s, v = np.linalg.svd(a)
    return u @ v


def chain(r, e, weight=0.21):
    n = len(r)
    r = r.astype("d").copy()
    e = e.astype("d").copy()
    r[0] = np.eye(3)
    e[0] = 0.0
    Y = r.reshape(n, -1, 9)
    b = []
    z = e[0]
    for i in range(1, n):
        d = np.arccos(np.clip((Y[i - 1] @ Y[i].T - 1) * 0.5, -1, 1))
        s = z[:, None] - weight * np.power(d / 0.37, 2)
        b.append(s.argmax(0))
        z = s.max(0) + e[i]
    pick = [z.argmax()]
    for g in b[::-1]:
        pick.append(g[pick[-1]])
    return r[np.arange(n), pick[::-1]]


# Rasterized cloud silhouette
def contour(R, P, q, im, pts):
    h = (P @ R @ pts) + q[:, None]
    pix = (h[:2] / h[2]).astype("i")
    l, s = pix.min(1) - 4
    w, v = pix.max(1) + 5
    if l < 0 or s < 0 or w >= 320 or v >= 320:
        return 0.0
    z = np.zeros((v - s, w - l), "u1")
    z[pix[1] - s, pix[0] - l] = 1
    z = cv2.morphologyEx(z, cv2.MORPH_CLOSE, np.ones((5, 5), "u1"))
    cc, _ = cv2.findContours(z, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    xy = np.concatenate(cc, axis=0)[:, 0, :]
    return im[xy[:, 1] + s, xy[:, 0] + l].mean() / 255.0


# Learn dark points across all eight calibrated frame-zero views
def imgs(a):
    cap = cv2.VideoCapture(str(root / (a + ".mp4")))
    x = [cv2.cvtColor(cap.read()[1], cv2.COLOR_BGR2GRAY) for _ in range(48)]
    cap.release()
    return np.stack(x)


def first(a):
    c = rig[a]
    K = F(c["K"])
    h = K @ F(c["B"][0]) @ cloud.T + (K @ F(c["c"][0]))[:, None]
    u, v = (h[:2] / h[2]).astype(int)
    cap = cv2.VideoCapture(str(root / (a + ".mp4")))
    frame = cv2.cvtColor(cap.read()[1], cv2.COLOR_BGR2GRAY)
    cap.release()
    return frame[v, u]


def color(R, P, q, img):
    h = P @ R @ paint + q[None, :, None]
    xy = (h[:, :2] / h[:, 2:]).astype("i").clip(0, 319)
    return img[xy[:, 1], xy[:, 0]].mean(1)


def solve_with_color(a):
    p, q, I = edges(a)
    raw = imgs(a)
    dark = 1 / (1 + np.exp((raw.astype("f") - 102.0) / 14.0))
    g = np.load(out / (a + ".npz"))
    s = g["s"]
    V = g["R"]
    v = np.take_along_axis(V, s.argsort(axis=1)[:, ::-1, None, None], 1)
    groups = np.concatenate(
        [
            v,
            np.roll(v[:, :40], 1, axis=0),
            np.roll(v[:, :40], -1, axis=0),
            np.tile(np.eye(3, dtype="f"), (48, 1, 1, 1)),
        ],
        axis=1,
    )
    pts = F(cloud[::4].T)

    def score(opts):
        return np.array(
            [
                np.array([contour(r, p[j], q[j], I[j], pts) for r in rs])
                + 0.55 * color(rs, p[j], q[j], dark[j])
                for j, rs in enumerate(opts)
            ]
        )

    path = chain(groups, score(groups), 0.20)
    for step in (9.0, 4.0, 2.0, 1.0):
        dm = F(
            [
                cv2.Rodrigues(np.radians(z).astype("d") * step)[0]
                for z in itertools.product([-1.0, 0, 1], repeat=3)
            ]
        )
        opts = F(
            np.stack(
                [
                    path,
                    np.roll(path, 1, 0),
                    np.roll(path, -1, 0),
                    nearest(np.roll(path, 1, 0) + np.roll(path, -1, 0)),
                ],
                1,
            )
        )
        follow = (opts[:, :, None] @ dm).reshape(48, -1, 3, 3)
        path = chain(follow, score(follow), 0.15)
    return a, path


# Align silhouettes to subpixel gradient peaks
def measure(V, P, q, img, radius):
    h = V @ P.T + q
    uv = h[:, :2] / h[:, 2:] - 0.5
    # Foreground identification via alpha-shape approximation: a tangent disk outside
    # the projected body must contain no other projected surface samples.
    x0, y0 = np.floor(uv.min(0)).astype(int) - 10
    x1, y1 = np.ceil(uv.max(0)).astype(int) + 10
    n = 2
    u = (uv - [x0, y0]) * n
    z = np.ones(((y1 - y0) * n, (x1 - x0) * n), "u1")
    x, y = np.rint(u).astype(int).T
    z[y, x] = 0
    D = cv2.distanceTransform(z, cv2.DIST_L2, 5)
    ext = cv2.GaussianBlur(np.maximum(D - 1, 0), (0, 0), radius * n * 0.6)
    gx = cv2.Sobel(ext, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(ext, cv2.CV_32F, 0, 1)
    normal = np.column_stack((gx[y, x], gy[y, x]))
    ids = np.where(np.sum(normal**2, axis=1) > 1.0)[0]
    N = normal[ids]
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    # Check support at fractional coordinates in the original image.
    for i in range(2):
        t = u[ids] + radius * n * N
        ix, iy = np.rint(t).astype(int).T
        if i == 0:
            a = np.column_stack((gx[iy, ix], gy[iy, ix]))
            norm = np.linalg.norm(a, axis=1, keepdims=True)
            N2 = N + 0.75 * a / np.maximum(norm, 0.2)
            N = N2 / np.linalg.norm(N2, axis=1, keepdims=True)
            continue
        ok = D[iy, ix] > radius * n - 1.45
        ids = ids[ok]
        N = N[ok]
    # Reject disks whose interiors still overlap the projected cloud.
    t = uv[ids] + radius * N
    table = cv2.flann_Index(F(uv), dict(algorithm=1, trees=1))
    _, dist = table.knnSearch(F(t), 1, params=dict(checks=32))
    err = radius - np.sqrt(dist[:, 0])
    ok = err < 0.20
    ids = ids[ok]
    N = N[ok]
    if not len(ids):
        return np.zeros((0, 3)), np.zeros(0), np.zeros(0)
    a = uv[ids]
    H = h[ids]
    X = V[ids]
    delta = np.arange(-4.0, 4.01, 0.25)
    maps = F(a[:, None, :] + N[:, None, :] * delta[None, :, None])
    val = cv2.remap(
        img, maps, None, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    ).astype(float)
    z = np.abs(val[:, 6:] - val[:, :-6])
    t = delta[3:-3]
    scale = 1.8 if radius > 5 else 1.25
    m = (z + 1.0e-4) * np.exp(-0.5 * (t / scale) ** 2)
    k = np.clip(m.argmax(1), 1, len(t) - 2)
    r = np.arange(len(k))
    v = z[r, k]
    frac = (
        0.5
        * (z[r, k + 1] - z[r, k - 1])
        / np.maximum(0.5, 2 * v - z[r, k + 1] - z[r, k - 1])
    )
    dst = t[k] + 0.25 * np.clip(frac, -1, 1)
    conf = (np.minimum(v / 90.0, 1.2) ** 1.5) / (1 + (dst / scale) ** 2)
    norm3 = np.c_[N, -np.sum(N * (a + 0.5), axis=1)] @ P / H[:, 2, None]
    return np.cross(X, norm3), dst, conf


def fit(inp):
    name, old = inp
    cv2.setRNGSeed(0)  # Reset FLANN per clip, irrespective of worker scheduling.
    c = rig[name]
    K = np.array(c["K"])
    P = K @ c["B"]
    q = np.array(c["c"]) @ K.T
    vid = cv2.VideoCapture(str(root / (name + ".mp4")))
    poses = []
    for i, r in enumerate(old):
        _, img = vid.read()
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype("f")
        if i == 0:
            poses.append(np.eye(3))
            continue
        for radius in [6, 6, 5, 5, 4, 4, 3.5, 3.5]:
            J, y, w = measure(cloud @ r.T, P[i], q[i], gray, radius)
            JT = J.T * w
            dr = np.linalg.solve(JT @ J + np.eye(3) * 10, JT @ y)
            r = cv2.Rodrigues(dr)[0] @ r
        poses.append(r)
    return name, np.array(poses)


# Joint refinement with a robust angular acceleration penalty
def turn(R):
    return np.array([cv2.Rodrigues(z)[0][:, 0] for z in R[1:] @ R[:-1].swapaxes(1, 2)])


def optimize(inp):
    name, base = inp
    cv2.setRNGSeed(0)
    c = rig[name]
    K = np.array(c["K"])
    proj = K @ c["B"]
    q = np.array(c["c"]) @ K.T
    vid = cv2.VideoCapture(str(root / (name + ".mp4")))
    gray = [
        cv2.cvtColor(vid.read()[1], cv2.COLOR_BGR2GRAY).astype("f") for i in range(48)
    ]

    def forward(poses):
        return turn(poses)

    def diff(poses):
        D = np.zeros((47, 3, 48, 3))
        for k in range(3):
            for j in range(2):
                trial = poses.copy()
                trial[j::2] = cv2.Rodrigues(np.eye(3)[k] * 1.0e-5)[0] @ trial[j::2]
                dd = (forward(trial) - forward(poses)) * 1.0e5
                r = np.arange(47)
                D[r, :, r + ((r + j) % 2), k] = dd
        return np.diff(D, axis=0).reshape(-1, 144)

    poses = base.copy()
    for radius in [5.0, 4.0, 4.0, 4.0, 3.5, 3.5]:
        G = np.zeros((144, 144))
        b = np.zeros(144)
        for i, r in enumerate(poses):
            h = slice(3 * i, 3 * i + 3)
            if i == 0:
                G[h, h] = np.eye(3) * 1.0e10
                continue
            J, y, w = measure(cloud @ r.T, proj[i], q[i], gray[i], radius)
            w /= 1 + (y / 1.25) ** 2
            JT = J.T * w
            G[h, h] = JT @ J + np.eye(3) * 2000
            b[h] = JT @ y
        accel = np.diff(forward(poses), axis=0)
        W = 40000.0 / (1 + np.sum(accel**2, axis=1) / 0.055**2)
        d = diff(poses)
        dt = d.T * np.repeat(W, 3)
        G += dt @ d
        b -= dt @ accel.ravel()
        dr = np.linalg.solve(G, b).reshape(-1, 3)
        poses = np.stack([cv2.Rodrigues(v)[0] for v in dr]) @ poses
        poses[0] = np.eye(3)
    return name, poses


# Fit signed traces and find the best disjoint assignment
def norm(x):
    return x / np.maximum(1.0e-8, np.linalg.norm(x, axis=-1, keepdims=True))


def evaluate(Q, y, extras=6):
    # 9-parameter linear relaxation for the initial outer product
    r = len(Q)
    D = Q.reshape(r, 40, 9)
    m = np.linalg.pinv(D, rcond=0.02) @ y.T
    a, _, b = np.linalg.svd(m.swapaxes(1, 2).reshape(-1, 3, 3))
    x = np.concatenate((a[:, :, 0], b[:, 0, :]), axis=1)
    stream = np.tile(y, (r, 1))

    # tangent-space iteratively reweighted Gauss Newton
    def improve(x):
        for scale in [
            0.6,
            0.4,
            0.25,
            0.18,
            0.13,
            0.1,
            0.075,
            0.06,
            0.05,
            0.04,
            0.035,
            0.03,
            0.03,
            0.03,
        ]:
            u, v = np.split(x.reshape(r, len(y), 6), 2, axis=2)
            A = (
                (Q.reshape(r, 120, 3) @ v.swapaxes(1, 2))
                .transpose(0, 2, 1)
                .reshape(-1, 40, 3)
            )
            B = (
                (Q.swapaxes(-2, -1).reshape(r, 120, 3) @ u.swapaxes(1, 2))
                .transpose(0, 2, 1)
                .reshape(-1, 40, 3)
            )
            res = stream - (A @ u.reshape(-1, 3, 1))[:, :, 0]
            J = np.concatenate((A, B), axis=-1)
            JT = J.swapaxes(1, 2) / (1 + (res[:, None, :] / scale) ** 2)
            diag = np.zeros((len(x), 2, 6))
            diag[:, 0, :3] = x[:, :3]
            diag[:, 1, 3:] = x[:, 3:]
            dx = np.linalg.solve(
                JT @ J + 30 * diag.swapaxes(1, 2) @ diag + np.eye(6) * 0.02,
                JT @ res[:, :, None],
            )[:, :, 0]
            x = norm((x + dx).reshape(-1, 2, 3)).reshape(-1, 6)
        return np.log1p((res / 0.035) ** 2).mean(-1), x

    e, x = improve(x)
    rng = np.random.default_rng(422)
    for i in range(extras):
        f, z = improve(norm(rng.normal(size=(len(x), 2, 3))).reshape(-1, 6))
        x[f < e] = z[f < e]
        e = np.minimum(e, f)
    return e.reshape(r, -1), x.reshape(r, -1, 6)


def solve(R):
    results = {}
    for i, j in itertools.combinations(label, 2):
        A, B = [np.stack([R[a][s : s + 40] for s in range(9)]) for a in (i, j)]
        Q = (A[:, None].swapaxes(-1, -2) @ B[None]).reshape(-1, 40, 3, 3)
        e, x = evaluate(Q, np.array(list(units.values())))

        for k in range(4):
            n = int(e[:, k].argmin())
            results[i + j, names[k]] = (float(e[n, k]), n, x[n, k])

    def assign(left, n):
        if not left:
            yield 0.0, []
            return
        for a, b in itertools.combinations(sorted(left), 2):
            for s, z in assign(left - {a, b}, n + 1):
                yield s + results[a + b, names[n]][0], [a + b] + z

    ranked = sorted(assign(set(label), 0))
    print("best/next", ranked[:2])
    solution = {}
    for pair, k in zip(ranked[0][1], names):
        e, n, u = results[pair, k]
        print(pair, k, "starts", divmod(n, 9), "loss", round(e, 4))
        for a, s, v in zip(pair, divmod(n, 9), u.reshape(2, 3)):
            solution[a] = dict(channel=k, start=s, axis=v.tolist())
    return solution


# Refine well-conditioned directions for the winning hypothesis
def local(R, k, guess):
    ids = sorted(q for q, w in guess.items() if w["channel"] == k)
    start = [guess[h]["start"] for h in ids]
    v = np.array([guess[h]["axis"] for h in ids])
    A, B = [R[h][t : t + 40] for h, t in zip(ids, start)]
    H = A.swapaxes(1, 2) @ B

    for i in range(40):
        y = np.array(units[k]) - v[0] @ H @ v[1]
        J = np.c_[
            H @ v[1] @ (np.eye(3) - np.outer(v[0], v[0])),
            (v[0] @ H) @ (np.eye(3) - np.outer(v[1], v[1])),
        ]
        w = 1 / np.sqrt(1 + (y / 0.018) ** 2)
        a, s, b = np.linalg.svd(J * w[:, None], full_matrices=False)
        # Suppress directions that amplify absolute perturbations by more than 20 times.
        g = s > 0.05
        dx = b[g, :].T @ ((a[:, g].T @ (y * w)) / s[g])
        v = norm(v + dx.reshape(2, 3))
        if np.linalg.norm(dx) < 1.0e-7:
            break
    return dict(zip(ids, v))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--grid", type=int, default=91003)
    args = parser.parse_args()
    args.scratch.mkdir(parents=True, exist_ok=True)
    initialize(args.assets, args.scratch)
    scan(args.grid)
    tone = np.stack([first(a) for a in label])
    anchors = F(cloud[(tone < 105).sum(0) >= 6][::10].T)
    with ProcessPoolExecutor(
        max_workers=4, initializer=initialize, initargs=(root, out, anchors)
    ) as pool:
        coarse = dict(pool.map(solve_with_color, label))
        refined = dict(pool.map(fit, coarse.items()))
        tracks = dict(pool.map(optimize, refined.items()))
    np.savez(out / "tracks.npz", **tracks)
    answer = solve(tracks)
    for k in units:
        for name, axis in local(tracks, k, answer).items():
            answer[name]["axis"] = axis.tolist()
    (out / "answer.json").write_text(json.dumps(answer, indent=2) + "\n")


if __name__ == "__main__":
    main()
