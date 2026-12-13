"""Exercise the full offline render path with a two-second synthetic project."""
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np


def check_captions(root, ffmpeg):
    # The input has a solid black band here. Check the decoded pixels, not just ASS.
    raw = subprocess.check_output([
        *ffmpeg, "-ss", "0.6", "-i", "sample.mp4", "-frames:v", "1",
        "-vf", "crop=1200:200:360:840", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"
    ], cwd=root)
    r, g, b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).T
    white = (r > 200) & (g > 200) & (b > 200)
    yellow = (r > 190) & (g > 160) & (b < 120)
    if min(white.sum(), yellow.sum()) < 200:
        raise RuntimeError("Missing white or yellow caption pixels. Check libass and CJK fonts.")


def run(root):
    ffmpeg = ["ffmpeg", "-nostdin", "-v", "error"]
    sources = {
        "test.mp4": "testsrc2=size=640x360:rate=50:duration=2,drawbox=y=260:h=100:c=black:t=fill",
        "line.wav": "sine=frequency=523:sample_rate=24000:duration=1.5",
        "music.wav": "sine=frequency=196:sample_rate=48000:duration=3",
        "bed.wav": "anoisesrc=color=pink:sample_rate=24000:duration=2:seed=42",
    }
    for name, source in sources.items():
        args = ["-c:v", "libx264", "-preset", "ultrafast"] if name.endswith(".mp4") else []
        subprocess.run([*ffmpeg, "-f", "lavfi", "-i", source, *args, name], cwd=root, check=True)

    job = {
        "duration": 2,
        "clips": [
            {"file": "test.mp4", "start": 0, "end": 1},
            {"file": "test.mp4", "start": 1, "end": 1.5, "speed": 0.5},
        ],
        # A local take prevents speech synthesis from making a network request.
        "lines": [{"start": 0.1, "end": 1.9, "text": "测试*进球*", "wav": "line.wav"}],
        "music": {"file": "music.wav"},
        "ambience": {"bed": "bed.wav", "start": 0, "end": 2},
    }
    (root / "job.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
    cli = [sys.executable, "-B", str(Path(__file__).resolve().with_name("produce.py")), "job.json"]
    subprocess.run([*cli, "--check"], cwd=root, check=True)
    subprocess.run([*cli, "--work", "build", "-o", "sample.mp4"], cwd=root,
                   check=True, stdout=subprocess.DEVNULL)

    # The production quality check also decodes the file and verifies loudness and peak.
    report = json.loads((root / "build" / "report.json").read_text(encoding="utf-8"))
    video, audio = report["streams"]
    if (video["codec_name"] != "h264" or video["width"] != 1920 or video["height"] != 1080
            or Fraction(video["avg_frame_rate"]) != 25 or int(video["nb_frames"]) != 50
            or audio["codec_name"] != "aac" or audio["channels"] != 2
            or int(audio["sample_rate"]) != 48000
            or any(abs(float(s["duration"]) - 2) > 0.045 for s in (video, audio))):
        raise RuntimeError(f"Unexpected MP4 streams: {report['streams']}")
    check_captions(root, ffmpeg)
    print(f"PASS  2 s | H.264 1080p25 | AAC 48 kHz stereo | white + yellow captions | "
          f"{report['integrated_lufs']} LUFS | {report['true_peak_dbtp']} dBTP")


if __name__ == "__main__":
    for command in ("ffmpeg", "ffprobe"):
        if not shutil.which(command):
            sys.exit(f"Missing {command} on PATH")
    with tempfile.TemporaryDirectory(prefix="football-highlights-") as tmp:
        run(Path(tmp))
