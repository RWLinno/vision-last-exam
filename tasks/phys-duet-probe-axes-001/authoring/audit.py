"""Author-side replay, identifiability test and scoring of archived predictions."""

from itertools import combinations
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

from replay import generate

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
sys.path.insert(0, str(TASK / "tests"))
from evaluate import grade, load


def read(path):
    return json.loads(path.read_text())


def replay(raw, truth, traces):
    regenerated, readings = generate(raw)
    assert readings == traces
    for name, item in regenerated.items():
        ref = truth[name]
        assert item["channel"] == ref["channel"] and item["start"] == ref["start"]
        assert np.linalg.norm(np.subtract(item["axis"], ref["axis"])) < 1e-13


def rotations(raw):
    # Independent polar projection via the symmetric inverse square root.
    for name, data in raw.items():
        r = np.array(data)
        assert r.shape == (48, 3, 3) and np.min(np.linalg.det(r)) > 0.999
        w, v = np.linalg.eigh(r.transpose(0, 2, 1) @ r)
        r = r @ (v / np.sqrt(w[:, None, :])) @ v.transpose(0, 2, 1)
        yield name, np.linalg.solve(r[0], r)


def certificate(q, truth, traces):
    windows = {a: np.stack([r[i : i + 40] for i in range(9)]) for a, r in q.items()}
    print(
        "channel | max rounding error | best wrong relaxed RMS | sigma_min | diameter (deg)"
    )
    for k, y in traces.items():
        cases = []
        for a, b in combinations(sorted(q), 2):
            h = (windows[a][:, None].swapaxes(-1, -2) @ windows[b][None]).reshape(
                81, 40, 9
            )
            # All of R^9 is allowed. This lower-bounds the unit rank-one fit error.
            z = np.linalg.pinv(h) @ y
            rms = np.linalg.norm((h @ z[..., None])[..., 0] - y, axis=1) / np.sqrt(40)
            cases.extend((e, a, b, *divmod(i, 9)) for i, e in enumerate(rms))
        cases.sort()
        _, a, b, s, t = cases[0]
        assert len(cases) == 2268 and cases[1][0] > 5e-6
        assert truth[a]["channel"] == truth[b]["channel"] == k
        assert (s, t) == (truth[a]["start"], truth[b]["start"])
        h = (windows[a][s].transpose(0, 2, 1) @ windows[b][t]).reshape(40, 9)
        outer = np.outer(truth[a]["axis"], truth[b]["axis"]).ravel()
        deviation = np.max(abs(h @ outer - y))
        assert deviation < 5e-6
        sigma = np.linalg.svd(h, compute_uv=False)[-1]
        diameter = np.degrees(2 * np.arcsin(np.sqrt(40) * 5e-6 / sigma))
        assert 0 < diameter < 6
        print(
            f"{k} | {deviation:.8g} | {cases[1][0]:.8g} | {sigma:.8f} | {diameter:.5f}"
        )


def score(path, ref, key):
    guess = read(path)
    channels = sum(ref[a]["channel"] == p["channel"] for a, p in guess.items())
    starts = sum(ref[a]["start"] == p["start"] for a, p in guess.items())
    errors = {}
    for k in sorted({x["channel"] for x in ref.values()}):
        ids = sorted(a for a, p in ref.items() if p["channel"] == k)
        dots = np.array(
            [
                np.dot(ref[a]["axis"], guess[a]["axis"])
                / np.linalg.norm(guess[a]["axis"])
                for a in ids
            ]
        )
        angles = np.degrees(np.arccos(np.clip(dots, -1, 1)))
        if max(180 - angles) < max(angles):
            angles = 180 - angles
        errors.update(zip(ids, angles))
    worst = max(errors.values())
    reward = grade(path, key)[0]
    print(
        f"{path.stem:17} {channels} {starts} {sum(e <= 6 for e in errors.values())} {worst:8.4f} {reward}"
    )
    return reward


def controls(truth, key):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "answer.json"

        def check(data, expected):
            p.write_text(json.dumps(data))
            assert grade(p, key)[0] == expected

        check(
            {
                a: dict(channel=f"D{i // 2 + 1}", start=4, axis=[1, 0, 0])
                for i, a in enumerate(sorted(truth))
            },
            0,
        )
        a, b = sorted(x for x in truth if truth[x]["channel"] == "D1")
        data = read(TASK / "tests/gt.json")
        for name, expected in [(a, 0), (b, 1)]:
            data[name]["axis"] = [-x for x in data[name]["axis"]]
            check(data, expected)
        for dt, expected in [(1, 1), (2, 0)]:
            data[a]["start"] = truth[a]["start"] + (
                dt if truth[a]["start"] <= 4 else -dt
            )
            check(data, expected)
        for bad in [True, 4.0, 9, -1]:
            data[a]["start"] = bad
            check(data, 0)
        axis = np.array(truth[a]["axis"])
        tangent = np.cross(axis, [0, 0, 1])
        tangent /= np.linalg.norm(tangent)
        for angle, expected in [(5.9999, 1), (6.0001, 0)]:
            t = np.radians(angle)
            candidate = dict(
                truth[a], axis=(np.cos(t) * axis + np.sin(t) * tangent).tolist()
            )
            check({**truth, a: candidate}, expected)


if __name__ == "__main__":
    raw = read(HERE / "rotations.json")
    truth = read(TASK / "tests/gt.json")
    key = load(TASK / "tests/gt.json")
    traces = read(TASK / "environment/assets/sensors.json")
    replay(raw, truth, traces)
    certificate(dict(rotations(raw)), truth, traces)
    controls(truth, key)
    print(
        "prediction        channels / exact starts / axes within 6 deg / worst deg / score"
    )
    for path in sorted((HERE / "evidence").glob("*.json")):
        result = score(path, truth, key)
        assert result == int(path.stem not in {"trial", "trial2", "grid-73031", "calibration"})
    for path in sys.argv[1:]:
        score(Path(path), truth, key)
