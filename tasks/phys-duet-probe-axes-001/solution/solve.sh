#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
ws="${VLE_WORKSPACE_DIR:-/workspace}"
mkdir -p "$ws"
# Cached output of the video and calibration reconstruction in authoring/vision.
# The verifier checks the independent simulator record in tests/gt.json.
cp "$here/fit.json" "$ws/answer.json"
