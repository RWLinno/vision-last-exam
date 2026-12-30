"""Compare decoded frames to hashes of the corresponding source crops."""

import hashlib
import json
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
assets = here.parent / "environment/assets"
for name, record in json.loads((here / "crops.json").read_text()).items():
    clip = str(assets / f"{name}.mp4")
    streams = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", clip]
        )
    )["streams"]
    assert len(streams) == 1 and streams[0]["codec_type"] == "video"
    assert streams[0]["avg_frame_rate"] == "24/1"
    assert streams[0]["width"] == streams[0]["height"] == 320
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            clip,
            "-an",
            "-pix_fmt",
            "yuv420p",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    assert len(raw) == 48 * 320 * 320 * 3 // 2
    assert hashlib.sha256(raw).hexdigest() == record["crop_yuv420p"]
    print(name, "48 frames match")
