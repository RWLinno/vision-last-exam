"""Negative control. Replace body motion by the shortest turn of the viewing ray."""

import json
import sys
from pathlib import Path
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solution"))
import solve


def sightline(record):
    b = np.array(record["B"])
    c = np.array(record["c"])
    rays = (b.transpose(0, 2, 1) @ c[..., None])[..., 0]
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)
    turns = []
    for ray in rays:
        cross = np.cross(rays[0], ray)
        size = np.linalg.norm(cross)
        angle = np.arctan2(size, rays[0] @ ray)
        turns.append(cv2.Rodrigues(cross * angle / max(size, 1e-12))[0])
    return np.stack(turns)


if __name__ == "__main__":
    assets, target = map(Path, sys.argv[1:])
    solve.initialize(assets, target.parent)
    rotations = {k: sightline(v) for k, v in solve.rig.items()}
    guess = solve.solve(rotations)
    for channel in solve.units:
        for name, axis in solve.local(rotations, channel, guess).items():
            guess[name]["axis"] = axis.tolist()
    target.write_text(json.dumps(guess, indent=2) + "\n")
