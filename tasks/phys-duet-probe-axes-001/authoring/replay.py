"""Generate Duet sensor traces and answer key from the released motion record."""

import json
from pathlib import Path
import sys

import numpy as np


def generate(raw):
    rng = np.random.default_rng(143288)
    order = rng.permutation(sorted(raw))
    truth, traces = {}, {}
    for k, pair in enumerate(order.reshape(-1, 2), 1):
        vectors = []
        for name in pair:
            unit = rng.normal(size=3)
            unit /= np.linalg.norm(unit)
            start = int(rng.integers(9))
            truth[str(name)] = dict(channel=f"D{k}", start=start, axis=unit.tolist())
            l, _, r = np.linalg.svd(raw[name])
            rot = l @ r
            vectors.append(rot[0].T @ rot[start : start + 40] @ unit)
        traces[f"D{k}"] = (vectors[0] * vectors[1]).sum(axis=1).round(5).tolist()
    return dict(sorted(truth.items())), traces


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    truth, traces = generate(
        json.loads(Path(__file__).with_name("rotations.json").read_text())
    )
    for name, obj in [("gt", truth), ("sensors", traces)]:
        (out / f"{name}.json").write_text(json.dumps(obj, indent=2) + "\n")
