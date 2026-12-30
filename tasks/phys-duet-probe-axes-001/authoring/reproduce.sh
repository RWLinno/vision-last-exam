#!/usr/bin/env bash
# Run from a clean checkout. Only the public inputs and solver enter the fit.
set -euo pipefail
cd "$(dirname "$0")/.."
py="${VLE_PYTHON:-python3}"
export PYTHONDONTWRITEBYTECODE=1
out=$(mktemp -d)
echo "Results in $out"
mkdir "$out/input" "$out/solver"
cp environment/assets/* "$out/input/"
cp solution/{solve.py,solve.sh,orient.cpp} "$out/solver/"
(
  cd "$out"
  VLE_WORKSPACE_DIR="$out/input" bash solver/solve.sh
)
"$py" tests/evaluate.py "$out/input/answer.json" "$out/log"
test "$(cat "$out/log/reward.txt")" = 1
"$py" authoring/check_media.py
"$py" authoring/replay.py "$out/replay"
"$py" authoring/audit.py "$out/input/answer.json"
echo "Verified fresh reconstruction, frame hashes, probe replay and uniqueness bounds."
