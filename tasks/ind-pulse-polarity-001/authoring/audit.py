"""Validate the frozen trial and reconstruct the sensor records in a fresh directory."""

import hashlib, json, shutil, sys, subprocess
from pathlib import Path
import numpy as np

if not __debug__:
    raise RuntimeError("Verification requires Python assertions")
for manifest in ["frozen.sha256", "submission.sha256"]:
    for row in Path(manifest).read_text().splitlines():
        digest, rel = row.split(None, 1)
        assert hashlib.sha256(Path(rel).read_bytes()).hexdigest() == digest, rel

work = Path("generation")
(work / "public").mkdir(parents=True)
shutil.copy("state.npz", work)
shutil.copy("screen.npy", work)
subprocess.run([sys.executable, "../generate.py", "screen", "6"], cwd=work, check=True)
files = ["public/encoder.json", "public/pulse.json", "key.json"]
for file in files:
    assert json.loads(Path(file).read_text()) == json.loads(
        (work / file).read_text()
    ), file
print("Frozen files match. Source replay passed.")
