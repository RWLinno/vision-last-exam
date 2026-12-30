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
