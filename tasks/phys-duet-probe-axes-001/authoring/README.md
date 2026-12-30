# Duet | What the recordings determine

**Result.** The four signed traces determine a single assignment and exact
integer starts **given the recorded motion**. All consistent axes for that
motion agree to within 0.72° after a common sign choice for each pair.
Recovering motion from the supplied pixels is a separate estimation problem.
An offline reconstruction using only the contestant files passes the 6°
and one-frame test. That experiment does not prove injectivity of an unknown
renderer or exact recovery of real-valued axes from five-decimal readings.

## Reproduce the two checks separately

Run from the task directory with Python, NumPy, OpenCV, FFmpeg and a C++17
compiler. The first block can be run with only the two solver source files
and the contents of `environment/assets`. It reads no simulator records,
reference answers, previous fits or grading code.

```sh
work=$(mktemp -d)
python3 authoring/vision/solve.py environment/assets "$work/fit"
python3 authoring/vision/calibration_only.py environment/assets "$work/control.json"
```

The second block is for reviewers. It regenerates the labels, checks decoded
frames against the archived crop hashes, audits all discrete hypotheses and
rescores both new and archived submissions.

```sh
python3 authoring/replay.py "$work/replay"
python3 authoring/check_media.py
python3 authoring/audit.py "$work/fit/answer.json" "$work/control.json"
python3 tests/evaluate.py "$work/fit/answer.json" "$work/logs"
```

The Harbor oracle copies a cached public-input reconstruction from
`solution/fit.json`. Its axes differ from `tests/gt.json`. The full solver
is included to let reviewers check the visual inference independently.
Only the contents of `environment/assets` reach the contestant.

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

## Public-input reconstruction and controls

All counts are out of eight films. Axis counts use one sign per pair.
The verifier requires every field on every film to pass simultaneously.

| Prediction | Correct channels | Exact starts | Axes within 6° | Worst axis | Reward |
|---|---:|---:|---:|---:|---:|
| Cached reference, grid 91003 | 8 | 8 | 8 | 2.95° | 1 |
| Packaged solver, macOS | 8 | 8 | 8 | 2.59° | 1 |
| Packaged solver, Linux | 8 | 8 | 8 | 2.53° | 1 |
| Packaged solver, offline Docker | 8 | 8 | 8 | 2.53° | 1 |
| Viewing-ray control, no RGB | 2 | 0 | 0 | 92.34° | 0 |
| Astra High, session 1 | 8 | 8 | 6 | 14.26° | 0 |
| Astra High, session 2 | 8 | 8 | 4 | 16.43° | 0 |

**Sensitivity.** The original reference used a smoothing weight of 40,000.
With that weight fixed, six of seven rotation grids passed. Grids 88001,
91003, 101111, 111119, 138053 and 155021 gave exact starts and worst
axis errors of 2.83°–3.81°. At 73031 the start for A missed by two frames
and the worst axis error reached 16.73°. Use `--grid N` to vary the search.
The archived fits in `evidence/` show the failure too. Numerical libraries
and grid initialization affect local minima. These are sensitivity tests
on one instance, not independent draws from a population of tasks.

**Controls.** A prompt-only guess using consecutive letters, common start
4 and the x-axis scores zero. The no-RGB control uses the calibrated
camera-to-origin rays expressed in frame-zero coordinates, takes the
shortest turn from the first ray and runs the same channel/axis fitter.
Calibration tracks position but supplies no measurement of body rotation.
A uniform pairing guess succeeds with probability 1/2,520 before timing
and axis requirements. With unrestricted unknown rotation the traces
alone are invariant to rotating the latent probe trajectories together.
Without the traces the independent probe draws are invisible in the films.

**Blind evaluation.** Two fresh GPT-6.3-Astra High sessions used Codex
with local code execution, network access denied to the solving commands
and web_search=0. Each saw only the original blind prompt and the same
eleven input files. Neither received feedback or a reference fit.
Both missed the axes on C and H. The second also missed E and G.
The task and thresholds were frozen before the first attempt. Reference
solver tuning followed the first attempt and preceded the second. The
Harbor packaging clarifies paths and JSON validation. Both archived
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
