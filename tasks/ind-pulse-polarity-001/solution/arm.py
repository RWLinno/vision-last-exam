import cv2, numpy as np, json

C = json.load(open("public/arm.json"))
M = np.load("public/links.npz")
Y = np.vstack(list(json.load(open("public/encoder.json")).values()))


def fk(Y):
    T = {
        C["parent"]: np.broadcast_to(
            np.linalg.inv(C["camera_to_parent"]), (len(Y), 4, 4)
        )
    }
    i = 0
    J = []
    L = []
    for d in C["chain"]:
        a = T[d["parent"]] @ d["origin"]
        if d["axis"]:
            r = Y[:, i]
            c = np.cos(r)
            s = np.sin(r)
            i += 1
            a[:, :, :2] = a[:, :, :2] @ np.array([[c, -s], [s, c]]).transpose(2, 0, 1)
            if i <= 7:
                J.append(a)
        T[d["child"]] = a
        if d["child"] + "_vertices" in M.files:
            L.append(a)
    return np.stack(J, axis=1), np.stack(L, axis=1)


names = [t[:-9] for t in M.files if t.endswith("_vertices")]

import ctypes as ct
from concurrent.futures import ThreadPoolExecutor

pool = ThreadPoolExecutor(4)


def prep():
    V = []
    F = []
    L = []
    nv = nf = 0
    for j, t in enumerate(names):
        v = M[t + "_vertices"]
        f = M[t + "_faces"]
        e = f * len(v) + np.roll(f, -1, axis=1)
        r = (f + np.roll(f, -1, axis=1) * len(v)).flatten()
        i = e.flatten().argsort()
        a = np.minimum(np.searchsorted(e.flatten()[i], r), len(i) - 1)
        adj = np.where(e.flatten()[i[a]] == r, i[a] // 3 + nf, -1).reshape(f.shape)
        V.append(v)
        L.append(np.full(len(v), j))
        F.append(np.c_[f + nv, adj])
        nv += len(v)
        nf += len(f)
    np.savez(
        "geom", V=np.vstack(V), F=np.vstack(F).astype("i"), L=np.hstack(L).astype("i")
    )

    def video(t):
        cap = cv2.VideoCapture("public/" + t + ".mp4")
        return np.array(
            [cv2.cvtColor(cap.read()[1], cv2.COLOR_BGR2GRAY) for _ in range(53)]
        )

    np.save("gray", np.vstack(list(pool.map(video, "ABCDEF"))))


prep()
V, F, L = np.load("geom.npz").values()
G = np.load("gray.npy", mmap_mode="r")

rend = ct.CDLL("./render.so").render
ptr = lambda x: ct.c_void_p(x.ctypes.data)


def edges(Y, K):
    J, T = fk(Y)
    T = np.ascontiguousarray(T)
    K = np.array(K, dtype="d")

    def run(i):
        a = np.empty((15000, 9), "f")
        m = rend(len(V), len(F), ptr(V), ptr(L), ptr(F), ptr(T[i]), ptr(K), ptr(a))
        return a[:m].copy()

    a = list(pool.map(run, range(len(Y))))
    return J, np.repeat(np.arange(len(Y)), list(map(len, a))), np.vstack(a)





def design(J, i, a, K):
    x, y, iz, f, sg, d, l, gap, _ = a.T
    h = np.where(f, y + 0.5, x)
    v = np.where(f, x, y + 0.5)
    u = (h - K[1]) / K[0]
    w = (v - K[2]) / K[0]
    hx = np.where(f, -d, 1)
    hy = np.where(f, 1, -d)
    hz = -hx * u - hy * w
    pt = np.array([u / iz, w / iz, 1 / iz]).T
    grad = np.array([hx, hy, hz]).T * (iz * K[0])[:, None]
    A = np.empty((len(a), 10))
    A[:, 7] = -hz
    A[:, 8] = hx
    A[:, 9] = hy
    for k in range(7):
        r = J[:, k, :3, 2]
        shift = np.cross(J[:, k, :3, 3], r)
        A[:, k] = np.sum((np.cross(r[i], pt) + shift[i]) * grad, axis=1) * (k <= l + 2)
    return A


def match(i, a, rad):
    x, y, iz, f, sg, d, l, gap, _ = a.T
    r = np.round(x).astype(int)
    O = np.arange(-rad - 2, rad + 2)
    I = (i * 480 + np.where(f, r, y).astype(int)) * 768 + np.where(f, y, r).astype(int)
    ar = (
        G.ravel()
        .take((I[:, None] + np.where(f, 768, 1)[:, None] * O).clip(0, G.size - 1))
        .astype("f")
    )
    diff = ar[:, 1:] - ar[:, :-1]
    grad = diff[:, 1:-1] + 0.45 * (diff[:, 2:] + diff[:, :-2])
    offset = r[:, None] - x[:, None] + O[None, 1:-2] + 1
    score = (
        abs(grad) ** 0.8
        * np.exp(-0.42 * (offset / max(1, rad * 0.65)) ** 2)
        * (1 + 0.3 * (grad * sg[:, None] > 0))
    )
    p = score.argmax(1)
    z = np.arange(len(p))
    dm = diff[z, p]
    dp = diff[z, p + 2]
    e = grad[z, p]
    delta = 0.65 * (dp - dm) / (e + 1e-6)
    residual = r - x + p - rad + delta.clip(-0.75, 0.75)
    weights = (
        (abs(e).clip(0, 145) / 145) ** 1.2
        * (1 - 0.7 * (gap < 1))
        * (1 - 0.45 * (e * sg < 0))
        * (r > rad + 1)
        * (r < np.where(f, 480, 768) - rad - 1)
    )
    return residual, weights


def samples(i, a, allow=0):
    x, y, iz, f, sg, d, l, gap, _ = a.T
    r = np.round(x).astype(int)
    O = np.arange(-3, 3)
    I = (i * 480 + np.where(f, r, y).astype(int)) * 768 + np.where(f, y, r).astype(int)
    ar = (
        G.ravel()
        .take((I[:, None] + np.where(f, 768, 1)[:, None] * O).clip(0, G.size - 1))
        .astype("f")
    )
    ar[sg < 0] = ar[sg < 0, ::-1]
    delta = sg * (x - r)
    lo = (ar[:, 0] + ar[:, 1]) * 0.5
    hi = (ar[:, 4] + ar[:, 5]) * 0.5
    z = (lo + hi - ar[:, 2] - ar[:, 3]) / (hi - lo + 1e-5)
    h = np.rint(z * 4).astype(int)
    conf = np.clip(abs(hi - lo) / 125, 0, 1) ** 1.35 / (
        1 + (abs(ar[:, 0] - ar[:, 1]) / 18) ** 2 + (abs(ar[:, 4] - ar[:, 5]) / 18) ** 2
    )
    conf *= np.exp(-(((4 * z - h) / 0.38) ** 2)) * (abs(h) <= 3) * (abs(hi - lo) > 37)
    conf *= np.where(gap > 2, 1, 0.25) * (r > 3) * (r < np.where(f, 480, 768) - 3)
    # h determines [low,high] bounds
    d = d * (1 - 2 * f)
    w = np.sort(
        np.stack(
            [
                0.375 - d * 0.125,
                0.125 + d * 0.375,
                -0.375 + d * 0.125,
                -0.125 - d * 0.375,
            ],
            axis=1,
        ),
        axis=1,
    )
    w = np.concatenate([w - 0.5, w + 0.5], axis=1)
    # for x_r between -.5 and .5, if wmax=.5, w0=.0
    row = np.arange(len(w))
    h = h.clip(-3, 3)
    lower = w[row, h + 3] - delta
    upper = w[row, h + 4] - delta
    return lower, upper, conf
