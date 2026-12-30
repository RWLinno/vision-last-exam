# Duet review guide

[Watch the 76-second walkthrough](duet.mp4) · [Read the task](../instruction.md) · [Inspect the solver](../solution/solve.py)

The first blind attempt paired the videos correctly and found all eight
starting frames. Why did it fail? On one pair the predicted trace differs
from the recording by only 0.00321 RMS, yet both arrows point over 14° away
from their true directions. The allowed error is 6°.

![Recorded and predicted traces compared with the direction errors on the two clips](trace.svg)

The red curve uses the first submission's axes and the recorded rotations.
This isolates the effect of the axis error. The bar chart and video use the
archived reference fit. A fresh run can differ slightly.

## Reproduce the result

With Docker installed, run these two commands from the task directory.
The build downloads the packages in [the Dockerfile](../environment/Dockerfile).
The second command runs without a network connection. It mounts the task
read-only and writes temporary results inside the disposable container.

```sh
docker build -t vle-duet environment
docker run --rm --network none --cpus 4 --memory 8g \
  -v "$PWD:/review:ro" -w /review vle-duet bash authoring/reproduce.sh
```

Alternatively, with Python 3.11 or 3.12, NumPy, OpenCV, a C++17 compiler,
FFmpeg and ffprobe on your path, run `bash authoring/reproduce.sh`.
It prints a fresh output directory. In both cases a successful run prints
`Verified fresh reconstruction, frame hashes, probe replay and uniqueness bounds.`
A wrong answer causes a nonzero exit even though the benchmark verifier
itself returns zero for invalid submissions.

The script first copies the eleven contestant files and the three solver
files to a fresh directory. The same [Harbor oracle](../solution/solve.sh)
compiles the rotation search, decodes the videos, estimates the motion and
fits the probes. It has no cached answer. Only after it writes the answer
does the script run the grader and the independent checks.

| Question | Evidence | Scope |
|---|---|---|
| Can the released inputs yield a passing answer? | Fresh reconstruction scored by `tests/evaluate.py` | A constructive solution within the grading tolerance |
| Are the labels correct? | `replay.py` regenerates the probes, starts and 160 readings from the rotation records | Independent of the vision fit |
| Could another assignment fit the same motion? | `audit.py` checks every pair and start combination for every channel | Unique for the recorded motion, up to the sign and rounding bounds below |
| Do the pixels determine every real-valued angle exactly? | No such claim | Rendering, occlusion and quantization limit the inference |

The original Blender scenes are private. The reproducible pipeline begins
with the released video crops, calibration, cloud and recorded rotations.
The frame hashes check decoded crop integrity. They cannot reproduce the
original scene assets or independently validate the private render pipeline.

For a stricter separation, run the following from the task directory.
The first container sees only the input image built above and the solver.
It cannot read the reviewer records or the answer key.

```sh
out=$(mktemp -d)
docker run --rm --network none --cpus 4 --memory 8g \
  -v "$PWD/solution:/solver:ro" -v "$out:/out" vle-duet \
  python3 /solver/solve.py /workspace /out
docker run --rm --network none -v "$PWD/tests:/tests:ro" \
  -v "$out:/out" vle-duet python3 /tests/evaluate.py /out/answer.json /out/log
cat "$out/log/reward.txt"  # 1
```

## Where to look

1. At frame 0 the relative rotation is identity. Project the same 10,773
   body points through the eight calibrations. Points that project onto
   dark pixels in at least six views locate the handle, base and coiled
   cord. The outline of the metal cylinder alone leaves a roll ambiguity.
2. In C, follow the cord just to the right of the black base around frames
   12–20. In F at frame 20, the round lid faces the camera and the black
   handle projects above and to its right. After removing camera motion,
   C and F finish just 4.01° apart but differ by 90.78° at frame 20.
   In H, the handle moves across the top of the body and the cord swings
   out to the right of the base between frames 20 and 36. These are useful
   intermediate constraints even for takes with similar endpoints.
3. Search rotations by projecting support points onto image edges.
   Rescore candidates with the full cloud silhouette and dark-point
   agreement, then select continuous paths by dynamic programming.
   Refine the rotations against subpixel gradient peaks along contour
   normals. Downweight large angular accelerations in the smoothness term
   so impacts can change angular velocity abruptly.
4. Build relative rotation windows for every film pair and time offset.
   Initialize the two unit axes from a rank-one approximation and random
   restarts. Fit signed samples using robust residuals, then minimize the
   joint loss across the 2,520 disjoint channel assignments. Refine each
   fit in the well-conditioned directions of its local Jacobian. The
   algorithm uses all 48 video frames and all 40 samples per channel.

The fitted poses are estimates. For example, the macOS replay has over
5° of rotation error in A at frames 25–27. Robust fitting matters because
a few bad frames can otherwise dominate the axis estimates.

## A conditional uniqueness test

Take an unordered pair in alphabetical order and one start per film.
For sample j form the 3 × 3 matrix M_j = Q_a(s_a+j)^T Q_b(s_b+j).
Stack its row-major entries as row j of a 40 × 9 matrix H. With
x = vec(u_a u_b^T), the unrounded readings are Hx. Write ε = 0.000005.

* Every feasible fit has RMS error at most ε. For each of 28 × 9 × 9
  hypotheses per channel, solve least squares over **all** nine entries.
  Dropping the rank-one and unit constraints gives a lower bound on
  achievable RMS. Even the best incorrect hypothesis exceeds ε by a
  factor greater than 1,450. For the remaining hypothesis direct playback
  of the recorded probes satisfies every individual rounding interval.
* Each surviving H has full column rank. If x and x′ both fit then
  ‖x − x′‖₂ ≤ 2√40 ε / σ_min(H) = d by the triangle inequality.
  Both are unit vectors, so their inner product is at least 1 − d²/2.
  This inner product equals (u·u′)(v·v′) and is positive. A simultaneous
  sign flip makes both factors positive. Since neither exceeds one,
  each is at least 1 − d²/2. Thus the angle on **each** axis is bounded
  by 2 asin(d/2). A single sign flip would negate the signed samples.

| Channel | Max absolute replay error | Best wrong relaxed RMS | σ_min | Diameter bound |
|---|---:|---:|---:|---:|
| D1 | 4.780e-6 | 0.0199563 | 0.01153760 | 0.3141° |
| D2 | 4.892e-6 | 0.0072850 | 0.00505067 | 0.7175° |
| D3 | 4.993e-6 | 0.0246706 | 0.09463087 | 0.0383° |
| D4 | 4.915e-6 | 0.0083158 | 0.07751417 | 0.0468° |

The table uses recorded body rotations. Applying its small error bounds
directly to rotations estimated from pixels would be unjustified. The
following independent visual results measure error in the requested output
space, including the ill-conditioned D2 axes.

## Archived reconstructions and controls

All counts are out of eight films. Axis counts use one sign per pair.
The verifier requires every field on every film to pass simultaneously.

| Prediction | Correct channels | Exact starts | Axes within 6° | Worst axis | Reward |
|---|---:|---:|---:|---:|---:|
| Walkthrough reference, grid 91003 | 8 | 8 | 8 | 2.95° | 1 |
| Earlier replay, macOS | 8 | 8 | 8 | 2.59° | 1 |
| Earlier replay, Linux | 8 | 8 | 8 | 2.53° | 1 |
| Earlier replay, offline Docker | 8 | 8 | 8 | 2.53° | 1 |
| Viewing-ray control, no RGB | 2 | 0 | 0 | 92.34° | 0 |
| Astra High, session 1 | 8 | 8 | 6 | 14.26° | 0 |
| Astra High, session 2 | 8 | 8 | 4 | 16.43° | 0 |

The table records the runs used during development. The current solver
resets the OpenCV random seed per clip and uses four workers. Use the
`answer` row from a fresh run to inspect your own result.

**Sensitivity.** The original reference used a smoothing weight of 40,000.
With that weight fixed, six of seven rotation grids passed. Grids 88001,
91003, 101111, 111119, 138053 and 155021 gave exact starts and worst
axis errors of 2.83°–3.81°. At 73031 the start for A missed by two frames
and the worst axis error reached 16.73°. Use `--grid N` to vary the search.
The archived fits in `evidence/` show the failure too. Numerical libraries
and grid initialization affect local minima. These are sensitivity tests
on one instance, not independent draws from a population of tasks.

**Controls.** A prompt-only guess using consecutive letters, common start
4 and the x-axis scores zero. The [no-RGB control](calibration_only.py) uses the calibrated
camera-to-origin rays expressed in frame-zero coordinates, takes the
shortest turn from the first ray and runs the same channel/axis fitter.
Calibration tracks position but supplies no measurement of body rotation.
A uniform pairing guess succeeds with probability 1/2,520 before timing
and axis requirements. With unrestricted unknown rotation the traces
alone are invariant to rotating the latent probe trajectories together.
Without the traces the independent probe draws are invisible in the films.

Run `python3 authoring/calibration_only.py environment/assets /tmp/control.json`
and `python3 authoring/audit.py /tmp/control.json` to repeat the control.
Regenerate the figure with `python3 authoring/plot.py /tmp/trace.svg`.

**Blind evaluation.** Two fresh GPT-6.3-Astra High sessions used Codex
with local code execution, network access denied to the solving commands
and web_search=0. Each saw only the original blind prompt and the same
eleven input files. Neither received feedback or a reference fit.
Both missed the axes on C and H. The second also missed E and G.
The task and thresholds were frozen before the first attempt. Reference
solver tuning followed the first attempt and preceded the second. The
Harbor version reorganizes the wording and clarifies paths and JSON validation. Both archived
answers were rescored by the shipping verifier. Two misses establish
difficulty on this example, not a model failure rate.

## Origin of the measurements

Eight existing Blender Cycles rigid-body takes were selected for visible
motion in an earlier motion study. Duet uses that same set. Each body
has a fixed shape, including the modeled cord. A moving camera and the
body transform were logged for each frame. The controlled setting makes
the entire orientation history available independently of any inverse
vision method. No inference about real-world material parameters, exact
impact forces or an actual electronic instrument is required.

Fixed 320 × 320 crops preserve the decoded YUV420p samples of the source
recordings at 24 fps. All 384 decoded crops and state rows were checked
against the originals. For source intrinsics K subtract the crop origin
from the principal point. For world-to-camera rotation E, translation e,
world body origin p and model scale h, export B[t] = E[t] R[0] and
c[t] = (E[t] p[t] + e[t])/h. The cloud uses the same body frame and
scale. K and B are rounded to eight decimal places and c to six.
The scene projects are not included. See [NOTICE](../NOTICE) for credits.

`rotations.json` holds only the recorded 3 × 3 blocks. `replay.py` projects
them onto rotations by polar SVD, draws pairings, unit directions and starts
from a fixed seed, then evaluates the forward model before rounding. This
models two virtual co-rotating probes whose signed cosine is measured
after initial alignment. The choice is physically meaningful because a
rigidly mounted direction rotates with its body, and the dot product is
independent of a common rotation of the comparison frame. `audit.py`
independently uses a symmetric inverse square root and the outer-product
form to check the record. Reproduction starts from the released renders
and rotation logs and does not require access to the original Blender scenes.
