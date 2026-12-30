"""Recreate the walkthrough's diagnostic from the archived submissions."""

from pathlib import Path
import sys

import numpy as np

from audit import HERE, TASK, read, rotations


def chart():
    records = [
        read(HERE / f"evidence/{name}.json") for name in ("trial", "trial2", "fit")
    ]
    key = read(TASK / "tests/gt.json")
    q = dict(rotations(read(HERE / "rotations.json")))
    pair = ("C", "H")
    channel = key["C"]["channel"]
    measured = np.array(read(TASK / "environment/assets/sensors.json")[channel])
    prediction = records[0]
    tracks = []
    for clip in pair:
        p = prediction[clip]
        assert (p["channel"], p["start"]) == (channel, key[clip]["start"])
        t = p["start"]
        tracks.append(q[clip][t : t + 40] @ p["axis"])
    replay = np.sum(tracks[0] * tracks[1], axis=1)
    rms = np.sqrt(np.mean((measured - replay) ** 2))
    errors = []
    for run in records:
        a, b = [
            np.dot(key[c]["axis"], run[c]["axis"]) / np.linalg.norm(run[c]["axis"])
            for c in pair
        ]
        assert a * b > 0
        errors.append(np.degrees(np.arccos(np.clip(np.abs([a, b]), 0, 1))))
    ink, green, red, rule = "#142e2e", "#007665", "#ba3f22", "#cdd4ca"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="445" viewBox="0 0 1100 445">',
        "<title>Two nearly identical traces hide a 14-degree error in each probe direction.</title>",
        '<rect width="1100" height="445" fill="#f8f6ec"/>',
    ]

    def label(x, y, text, size=18, color=ink, bold=False):
        weight = 700 if bold else 400
        svg.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-family="Arial, sans-serif" font-size="{size}" font-weight="{weight}">{text}</text>'
        )

    def line(x, y, u, v, color=rule, width=1, dash=""):
        svg.append(
            f'<path d="M{x} {y} L{u} {v}" stroke="{color}" stroke-width="{width}" {dash}/>'
        )

    label(32, 46, "Duet   /   How can a close fit miss by 14°?", 31, ink, True)
    label(
        32,
        80,
        "Both blind attempts found the correct clips and start frames. The errors were in the directions.",
        19,
    )
    line(32, 104, 1068, 104, ink)
    label(32, 143, "Measured trace vs. attempt 1", 21, ink, True)
    label(616, 143, "Axis error on the two clips", 21, ink, True)
    for n in range(5):
        yy = 360 - 46 * n
        label(32, yy + 5, f"{0.66 + 0.07 * n:.2f}", 15)
        line(80, yy, 556, yy)
    dashed = 'stroke-dasharray="7 5"'
    for curve, color, width, dash in [
        (measured, green, 6, ""),
        (replay, red, 3, dashed),
    ]:
        xy = " ".join(
            f"{80 + i * 476 / 39:.2f},{360 - 184 * (y - 0.66) / 0.28:.2f}"
            for i, y in enumerate(curve)
        )
        svg.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="{width}" points="{xy}" {dash}/>'
        )
    label(80, 381, "0", 14)
    label(275, 381, "Sample", 14)
    label(540, 381, "39", 14)
    line(34, 410, 65, 410, green, 5)
    label(75, 416, "Recorded", 16)
    line(183, 410, 219, 410, red, 3, dashed)
    label(229, 416, "Replay", 16)
    label(336, 416, f"RMS difference   {rms:.5f}", 16)
    line(586, 132, 586, 417)
    for i, title in enumerate(["Attempt 1", "Attempt 2", "Reference"]):
        y = 191 + i * 70
        label(616, y + 13, title, 17, ink, True)
        for j, v in enumerate(errors[i]):
            h = y + j * 22
            color = red if v > 6 else green
            label(728, h + 4, pair[j], 15)
            line(752, h, 752 + v * 15, h, color, 11)
            label(762 + v * 15, h + 5, f"{v:.2f}°", 15, color, True)
    line(842, 164, 842, 372, ink, 2, dashed)
    label(810, 394, "6° limit", 15)
    label(616, 419, "Reference = archived fit shown in the video.", 15)
    return "\n".join(svg + ["</svg>", ""])


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(chart(), encoding="utf-8")
