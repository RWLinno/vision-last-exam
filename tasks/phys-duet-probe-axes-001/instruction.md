# Duet

Eight silent videos show the same milk frother tumbling in eight separate
simulations. The camera also moves. Imagine attaching an invisible arrow to
the frother in each video. The arrow stays fixed to the body, but it can
point in a different direction in each recording.

A device plays the videos in pairs. At each step it records one number, the
cosine of the angle between the two arrows after the initial alignment
defined below. You have four such traces. **For every video, recover its
trace, the frame where playback began and the direction of its arrow.**

## Inputs

All files are in `/workspace/`.

| Files | Contents |
|---|---|
| `A.mp4` through `H.mp4` | Eight 320 × 320 videos. Each has 48 frames numbered 0–47 at 24 fps. |
| `sensors.json` | Four channels D1–D4. Each holds 40 samples numbered 0–39 at 24 Hz. |
| `shape.json` | A shared, unordered point cloud of the body, including the handle and cord. Coordinates are in the body frame. |
| `optics.json` | The camera calibration and the body's tracked origin for every frame of each video. |

Each channel uses two distinct videos. Each video occurs exactly once.
Its start frame is an integer from 0 through 8, inclusive. The two starts
can differ. Sample 0 compares those two frames. Each subsequent sample
advances both videos by one frame, with no drift, skipping, interpolation
or reversal.

## What the device measures

Use column vectors. In video i, let u_i be the unknown unit vector of the
arrow in body coordinates. Let R_i(t) rotate body coordinates into world
coordinates at frame t. To compare separate takes, the device expresses
each motion relative to the orientation at **video frame 0**, even when
playback starts later.

    Q_i(t) = R_i(0)^T R_i(t)

For videos a and b starting at s_a and s_b, respectively, the device stores

    m[j] = dot(Q_a(s_a + j) u_a, Q_b(s_b + j) u_b)

rounded to five decimal places. The dot product is signed, with no gain or
bias. Swapping the two videos leaves the reading unchanged. Neither the
arrows nor any marks identifying them appear in the images. The device
does not supply the rotations Q_i or individual arrow measurements.

## How the body projects into a frame

For each video, K is the camera intrinsic matrix. B[t] maps the initial
body axes into the current camera axes. The vector c[t] is the location of
the moving body origin in camera coordinates, in the same units as the
point cloud. For any cloud point p, form

    h = K ( B[t] Q_i(t) p + c[t] )

The image coordinates are (h_x/h_z, h_y/h_z). The top-left pixel center
is (0.5, 0.5). Camera x points right, y down and z forward. Calibration
values are rounded as shown in the files. Expect changes in lighting,
clutter and partial occlusions. The cloud contains no colors or scenery.

## Output and scoring

Write a regular file `/workspace/answer.json` containing one UTF-8 JSON object.
Use exactly the eight uppercase keys A through H. Each value must be an
object with exactly these three fields.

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
