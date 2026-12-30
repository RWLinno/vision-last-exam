# Pulse · reviewer notes

[Watch the 79-second walkthrough](./pulse.mp4) · [Read the question](../instruction.md) · [Inspect the blind answer](./blind/answer.json)

A corrupted encoder row leaves two possible arm poses. They can project less than a tenth of a pixel apart. Can the video distinguish them after calibrating the shared camera?

## Start at B, frame 0

The upper left corner contains only part of the gripper. Channel 6 reads 54,966 µrad. A pulse of +320 implies 54,646 before injection. A pulse of −320 implies 55,286. The blind answer chose the latter. It recovered 162 of 163 active signs and all 155 clean rows.

1. Use the clean rows to project the link triangles onto the six videos. Fit focal length and principal point to strong edges, then refine with partly covered pixels. The recovered values in the walkthrough are (441.4332, 646.8117, 313.1102) px.
2. At column 33, rows 15 through 20, the grayscale values are 65, 64, 67, 136, 207 and 207. The local edge slope and a four-sample antialiasing approximation give a plausible signed displacement of +0.018 to +0.094 px. The two predictions are +0.0458 and −0.0458 px. This example shows one measurement, not a full decision.
3. At each accepted edge sample compute the loss for the negative pulse minus the loss for the positive pulse. In the walkthrough 145 samples contribute +30.15 and −7.29 in total, giving +22.86. Directly reprojecting the two poses leaves 141 matched samples. The gap stays above +19 even when the strongest sample is removed. [witness.py](witness.py) repeats both comparisons. The pinned Linux run retains 143 samples in the first comparison and gives +26.08.
4. Only after solving, compare with the original simulator record. The true rounded reading was 54,646. The reported value was too high by **320 µrad**.

## What is unique

The source log fixes a single key. [verify.py](verify.py) rounds the 13 recorded coordinates on each row and subtracts them from the supplied readings. Every active row has exactly one nonzero difference of the advertised magnitude. Clean rows have none. Forward kinematics recovers the logged tool position within 0.60 µm over all 318 rows. This cross-check uses another representation from the same simulation.

For the image estimate, fix the camera fitted on the 155 clean frames. Each remaining row has two costs. Every row has a strict winner, so any other sequence among the 2¹⁶³ possibilities increases at least one term and decreases none. This proves uniqueness **for this explicit objective at that calibration**. It does not establish that compressed pixels identify the answer under every conceivable imaging model.

| Test | macOS reference | Linux Docker |
| --- | ---: | ---: |
| Correct signs | 163/163 | 163/163 |
| Minimum loss gap at width 0.002 px | 3.809 | 3.718 |
| Widths recovering every sign | 5/5 | 5/5 |
| Leave one clip out of calibration | 6/6 | 6/6 |

The five transition widths are 0.001, 0.0015, 0.002, 0.0025 and 0.003 px. Each exclusion removes only clean frames from calibration. The solver still scores all active rows. Gaps are loss differences, not probabilities.

## How the task was made

The six Genesis head-camera replays predate the fault model. Each crop starts at (0, 42) and measures 768 × 480. Source start indices in clip order are 51, 78, 66, 55, 56 and 29. The camera offset and pulses were added for this task. Source frame indices, timestamps in simulation steps, poses and checksums are in `state.npz`. The original crop comparison exceeded 46.59 dB PSNR at all 318 indices. The full uncropped videos are outside this package.

We screened candidate channels and amplitudes on the original poses before drawing any signs. [screen.py](screen.py) compares the true projection with offsets of twice each candidate magnitude in both directions. [generate.py](generate.py) uses the archived screen to select cases with separation in both directions, reserves every fourth row of the concatenated array for calibration, and leaves other rows clean when nothing qualifies. Only then does it sample the signs. The screen and the solution share an edge model, so this selection favors signals that model can resolve. Small decoder changes can affect the screen. The archived values allow exact replay. The verifier derives the labels independently of that model.

## Reproduce from this task folder

Run `bash authoring/reproduce.sh` with Python 3, NumPy, OpenCV and Bash plus a C++17 compiler (set `CXX` to override `c++`). For the pinned environment on Linux, run

```bash
docker build -t vle-pulse environment
docker run --rm --network none --cpus 4 --memory 8g \
  -v "$PWD:/task:ro" vle-pulse bash /task/authoring/reproduce.sh
```

The script works in a temporary directory. The solver reads only the public assets and its own code. The script runs sensitivity tests, brings in the source records, checks the trial hashes, regenerates the task data and runs the shipped grader on both answers. Expect rewards **1** and **0**, in that order. The normal Harbor solver has no access to the reviewer files. The package reproduces the measurements and scoring from the supplied movies. It does not rerender the original scenes.

## What the blind run measures

One fresh Astra 6.3 High session used Codex with local code execution in a network-disabled sandbox (`web_search=0`). It received only the trial prompt and public files, with no feedback from the grader. [Prompt](blind/instruction.md) · [Method summary](blind/method.txt) · [Invocation digests](blind/invocations.tsv). These local hashes support file comparison, not independent provider attestation.

The task was selected after looking at outcomes. Of 33 exploratory designs tested in fresh sessions, 31 passed. Several shared assets. This is one of the two misses. Each design had one recorded submission. Neither this result nor the selection ratio estimates a general model failure rate. The video shows the macOS run. The Linux image gives slightly different measurements with the same verdict.

The original prompt and the shipped prompt use the same inputs, units and scoring thresholds. The Harbor version adds paths and explicit JSON validation rules. The recorded submission is well formed under both.
