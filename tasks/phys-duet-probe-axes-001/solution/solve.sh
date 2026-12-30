#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
ws="${VLE_WORKSPACE_DIR:-/workspace}"
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export PYTHONDONTWRITEBYTECODE=1
"${VLE_PYTHON:-python3}" "$here/solve.py" "$ws" "$scratch"
cp "$scratch/answer.json" "$ws/answer.json"
