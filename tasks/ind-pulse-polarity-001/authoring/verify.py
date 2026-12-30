"""Independent reconstruction from the logged robot and end-effector states."""

from pathlib import Path
import json, sys, os, cv2, numpy as np


def verify():
    src = np.load("state.npz")
    arm = json.load(open("public/arm.json"))
    K = np.array(json.load(open("lens.json"))["original"])
    assert K[0, 0] == K[1, 1] and np.max(abs(K - np.array(arm["K"]))) <= 5
    data = json.load(open("public/encoder.json"))
    gt = json.load(open("key.json"))
    pulses = json.load(open("public/pulse.json"))
    assert set(data) == set(pulses) == set(gt) == set("ABCDEF")
    audit = {}
    # FK in world coordinates, plus the fixed tool transform from the URDF.
    tip = np.array([[0, 0, 1, 0.175], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])
    obs = []
    q0 = []
    err = []
    Rerr = []
    for k in "ABCDEF":
        Q = src[k + "_joints"]
        assert np.all(np.diff(src[k + "_steps"]) > 0) and len(Q) == 53
        a = np.array(data[k])
        clean = np.rint(Q * 1e6).astype(int)
        j, mag = np.array(pulses[k]).T
        assert np.all((j >= 0) & (j <= 7)) and np.all((mag == 0) == (j == 0))
        delta = a - clean
        e = np.zeros_like(clean)
        polarity = np.sign(delta[np.arange(len(Q)), j - 1])
        e[np.arange(len(Q)), j - 1] = polarity * mag
        assert np.array_equal(delta, e) and np.all(abs(polarity) == (mag > 0))
        audit[k] = polarity.tolist()
        assert audit[k] == gt[k]
        for angles, expected, lift in zip(Q, src[k + "_wrist"], src[k + "_lift"]):
            T = np.eye(4)
            T[2, 3] = 1.0729 + lift
            for row, a in zip(arm["chain"][:8], list(angles[:7]) + [0.0]):
                M = np.array(row["origin"])
                if row["axis"] is not None:
                    M[:3, :3] = M[:3, :3] @ cv2.Rodrigues(np.array(row["axis"]) * a)[0]
                T = T @ M
            P = T @ tip
            err.append(np.linalg.norm(P[:3, 3] - expected[:3]))
            x, y, z, w = expected[3:] / np.linalg.norm(expected[3:])
            U = np.array(
                [
                    [
                        1 - 2 * y * y - 2 * z * z,
                        2 * (x * y - z * w),
                        2 * (x * z + y * w),
                    ],
                    [
                        2 * (x * y + z * w),
                        1 - 2 * x * x - 2 * z * z,
                        2 * (y * z - x * w),
                    ],
                    [
                        2 * (x * z - y * w),
                        2 * (y * z + x * w),
                        1 - 2 * x * x - 2 * y * y,
                    ],
                ]
            )
            Rerr.append(np.linalg.norm(P[:3, :3] - U))
    print(
        "max tool position error in m and rotation Frobenius error", max(err), max(Rerr)
    )
    assert max(err) < 1e-6 and max(Rerr) < 3e-6

    def compare(answer):
        assert set(answer) == set(audit)
        wrong = []
        for k, row in sorted(answer.items()):
            assert len(row) == 53 and all(
                type(v) == int and v in [-1, 0, 1] for v in row
            )
            wrong.extend(
                (k, i, int(v), audit[k][i])
                for i, v in enumerate(row)
                if v != audit[k][i]
            )
        return wrong

    expected = sum(int(v != 0) for row in audit.values() for v in row)
    assert expected == 163
    print("Pulse signs recovered from recorded states and readings", expected)
    assert not compare(json.load(open("answer.json")))
    metrics = np.load("features.npz")
    v = metrics["votes"][0]
    g = np.hstack([audit[k] for k in "ABCDEF"])
    assert np.isfinite(v).all() and np.all(np.sign(v) == g)
    print("Smallest nonzero score difference", np.min(v[g != 0] * g[g != 0]))
    print("Lens", metrics["K"])
    if os.getenv("CHECK_STABILITY", "1") == "1" and Path("stability.json").exists():
        rows = json.load(open("stability.json"))
        assert len(rows) == 11
        for r in rows:
            assert not compare(r["answer"]) and r["min_gap"] > 0
            print(
                "Mismatch count",
                r.get("omit", r.get("width")),
                len(compare(r["answer"])),
            )
    if len(sys.argv) > 1:
        bad = compare(json.load(open(sys.argv[1])))
        print("Incorrect items", len(bad), bad)
        print("blind correct", not bad)


if __name__ == "__main__":
    verify()
