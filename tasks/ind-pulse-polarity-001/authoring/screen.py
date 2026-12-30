"""Recompute the pre-injection screen for comparison, after solving."""

from arm import *
from pathlib import Path


def align(Q, K):
    J, i, a = edges(Q, K)
    A = design(J, i, a, K)
    lo, hi, w = samples(i, a)
    sel = (w > 0.03) & (np.minimum(abs(lo), abs(hi)) < 0.5)
    return i[sel], A[sel] * a[sel, 4:5], lo[sel], hi[sel], w[sel]


def cost(lo, hi, w, off, s=0.002):
    r = np.maximum(lo - off, off - hi)
    return -w * np.log(0.025 + 1 / (1 + np.exp(np.clip(r / s, -35, 35))))


def diagnostic(Q, K):
    i, D, lo, hi, w = align(Q, K)
    base = cost(lo, hi, w, 0)
    grid = np.rad2deg(np.array([10, 20, 40, 80, 160, 320]) * 1e-6)
    scores = np.zeros((len(Q), 7, len(grid), 2))
    for j in range(7):
        for k, amp in enumerate(grid):
            for m, sgn in enumerate([-1, 1]):
                y = D[:, j] * np.deg2rad(amp * sgn * 2)
                scores[:, j, k, m] = np.bincount(
                    i, weights=cost(lo, hi, w, y) - base, minlength=len(Q)
                )
    return scores


if __name__ == "__main__":
    lens = json.load(open("lens.json"))["original"]
    K = np.array([lens[0][0], lens[0][2], lens[1][2]])
    src = np.load("state.npz")
    q = np.vstack([src[k + "_joints"] for k in "ABCDEF"]).round(6)
    scores = diagnostic(q, K)
    print(
        "Max change from archived pre-injection screen",
        np.max(abs(scores - np.load("screen.npy"))),
    )
