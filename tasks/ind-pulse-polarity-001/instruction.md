# Pulse | Recover the polarity of lost calibration pulses

Six short clips show a simulated robot handling a bottle. A diagnostic board recorded the arm and finger angles. Some rows contain one injected calibration pulse. A log gives the affected channel and the pulse magnitude in each row, but the polarity was lost. Recover the polarity of every pulse using the camera and the rigid arm geometry.

## Inputs

All input files are in `/workspace/`.

A.mp4 through F.mp4 each have 53 frames at 768 × 480. Each letter in encoder.json and pulse.json names one clip. Row i corresponds to decoded frame i, starting at 0. There is no timing error. The bottle can hide parts of the hand, and some links can leave the frame. The video contains highlights, shadows, antialiasing and compression.

encoder.json contains 13 signed integers per frame in microradians. Divide by 1,000,000 to get radians. The first seven readings belong to the arm and the last six to the fingers.

Each row of pulse.json is [j, a]. The row [0, 0] denotes a clean calibration frame. A nonzero j is a one-based arm channel number, and a is a positive integer in microradians.

## Sensor model

The readings were synthesized from recorded joint angles. First round each true angle in microradians to the nearest integer. On a pulse frame, add either +a or −a to the rounded reading on channel j. There is no other encoder error. The pulse affects the recorded value only and has no effect on the physical motion.

Report +1 if the affected reading is too high and −1 if it is too low. Thus if your answer is s, the corrected reading is the reported value minus s times a. Report 0 for every clean row. The sign may change independently from one frame to the next. Do not assume uniform motion or interpolate missing readings.

## Geometry

arm.json provides the kinematic chain, a nominal pinhole matrix K for these crops and camera_to_parent, the transform from the camera frame into lifting_link. This root frame moves with the camera. Use right-handed rotations, homogeneous column vectors and metres.

For each entry in chain, transform from the child into the root by T_parent × origin × Rot(axis, angle). A null axis means a fixed joint with no reading. Consume the seven arm angles in order and then the six finger angles, skipping fixed entries. The root transform is identity.

links.npz contains the visual triangle meshes. For each modeled child L, L_vertices gives XYZ positions in its link coordinates and L_faces gives zero-based triangle vertex indices. The first two links are outside the useful view and intermediate frames may have no mesh. There is no bottle mesh or foreground mask.

Camera X points right, Y down and Z forward. Pixel centers are at (column + 0.5, row + 0.5) from the upper left edge. There is no lens distortion. The true focal length in pixels is identical along both axes and the true skew is zero. Three real-valued quantities (f, cx, cy) are unknown. Each is within 5 pixels of the value in K. The camera-to-parent transform is known. Do not submit the lens parameters.

## Answer

Write `/workspace/answer.json` as a JSON object with keys A through F. For each key, give an array of 53 integers in frame order, each −1, 0 or 1. Use ASCII minus signs. The full polarity log must be correct. Do not submit corrected angles or camera parameters.

Use a single UTF-8 JSON object with exactly the keys above. No duplicate keys, extra fields, booleans, strings as numbers or nonfinite values. The file must be at most 1 MiB. Use integer literals only. For example, a decimal point or an exponent makes a sign invalid.
