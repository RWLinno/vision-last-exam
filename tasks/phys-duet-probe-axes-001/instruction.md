# Duet

Eight moving cameras filmed eight separate simulated tumbles of the same milk
frother. A technician replayed the takes in pairs, comparing the orientation
of a virtual probe on each frother. Only four scalar comparison traces survive.
Recover the pairings, timing and probe axes.

## Recordings

All inputs are in `/workspace/`. Each of `A.mp4` through `H.mp4` occurs in
exactly one channel in `sensors.json` (D1 through D4). Each channel compares
two distinct films. All films are silent 320 × 320 renders with 48 frames
(0 through 47) at 24 fps. Each channel has 40 consecutive samples (0 through
39) at the same rate. Every film has its own unknown integer start from 0
through 8 inclusive. The first comparison uses the two corresponding start
frames. There is no drift, skipping, interpolation, reversal, gain or bias.

## Measurement

Each film i has an unknown, independently installed directed unit vector
u_i fixed in **body coordinates**. No physical probe or marking is visible.
Let R_i(t) rotate body coordinates to world coordinates. The playback device
aligns the films to the common frame-zero body axes before comparing them.
For column vectors define

    Q_i(t) = R_i(0)^T R_i(t).

For films a and b with starts s_a and s_b, sample j is

    m[j] = dot(Q_a(s_a + j) u_a, Q_b(s_b + j) u_b)

rounded to five decimal places. The dot product is signed. The order within
a pair does not matter. No single-probe trace, external reference axis or
Q matrix is supplied.

## Optical calibration

`shape.json` is a common unordered surface point cloud in body coordinates,
including the handle and cord. It omits colors, lights, table, shadows and
surroundings. For each film, `optics.json` contains camera intrinsics K,
48 rotations B[t] from the **frame-zero body axes** into the current camera
and 48 translations c[t] tracking the moving body origin in camera coordinates
in cloud units. Calibration is rounded as shown. A body point p at frame t
projects to the homogeneous image vector

    K ( B[t] Q_i(t) p + c[t] ).

Divide by the third component. Pixel centers start at (0.5, 0.5) at top left.
Positive x points right, positive y down and depth forward. Lighting changes,
clutter and partial occlusions are present.

## Output and scoring

Write a regular file containing a UTF-8 JSON object at `/workspace/answer.json`. Its keys must be exactly
the eight uppercase letters A through H. Each value must contain exactly

- `"channel"` — the channel string D1, D2, D3 or D4, used twice in total.
- `"start"` — a JSON integer from 0 through 8 inclusive.
- `"axis"` — an array of three finite JSON numbers in body x, y, z order,
  with Euclidean norm in [0.999, 1.001].

Use exact keys. Missing, extra or duplicate keys, invalid JSON, booleans in
numeric fields and nonstandard numbers score zero.

The score is one only if **all** assignments are correct, each start is within
one frame of its true value and each axis is within six degrees of the true
axis after normalization. Both limits are inclusive. For each pair the grader
allows one common sign (+1 or −1) applied to both submitted vectors. Flipping
only one changes the signed comparison. Every other outcome scores zero.
