from sense import *

raw = Y * 1e-6
ch, amp = np.vstack(list(json.load(open("public/pulse.json")).values())).T


def calibrate(q):
    K = np.array([C["K"][0][0], C["K"][0][2], C["K"][1][2]])
    for rad, scale in [
        (8, 5),
        (7, 4),
        (6, 3),
        (5, 2),
        (4, 1),
        (3, 0.8),
        (2, 0.5),
        (2, 0.3),
        (2, 0.25),
    ]:
        J, i, a = edges(q, K)
        D = design(J, i, a, K)[:, 7:]
        r, w = match(i, a, rad)
        A = D.T * (w / (1 + (r / scale) ** 2))
        K += np.linalg.solve(A @ D, A @ r)
    for s in [
        0.12,
        0.08,
        0.055,
        0.04,
        0.028,
        0.018,
        0.012,
        0.008,
        0.005,
        0.003,
        0.002,
        0.0015,
        0.001,
    ]:
        i, D, lo, hi, w = align(q, K)
        D = D[:, 7:]
        t = np.zeros(3)
        for step in range(6):
            e = D @ t
            l = lo - e
            h = e - hi
            d = np.maximum(l, h) / s
            p = 1 / (1 + np.exp(-np.clip(d, -35, 35)))
            W = w * (1 - p) / (1.025 - p)
            H = D.T @ ((W * p * (1 - p))[:, None] * D)
            t += np.linalg.solve(H, D.T @ (W * p * np.sign(l - h))) * s
        K += t
    return K


def predict(K, ss, qs=raw):
    i, D, lo, hi, w = align(qs, K)
    d = D[np.arange(len(i)), ch[i] - 1] * amp[i] * 1e-6

    def calc(scale):
        a = cost(lo, hi, w, d, scale) - cost(lo, hi, w, -d, scale)
        return np.bincount(i, weights=a, minlength=len(qs))

    return np.array([calc(s) for s in ss])


def encode(v):
    return {
        k: t.tolist() for k, t in zip("ABCDEF", np.split(np.sign(v).astype(int), 6))
    }


if __name__ == "__main__":
    import arm

    original = arm.G
    arm.G = original[ch == 0]
    K = calibrate(raw[ch == 0])
    arm.G = original
    print("Recovered lens", K)
    votes = predict(K, [0.002, 0.001, 0.0015, 0.0025, 0.003])
    np.savez("features.npz", votes=votes, K=K)
    Path("answer.json").write_text(json.dumps(encode(votes[0])) + chr(10))
