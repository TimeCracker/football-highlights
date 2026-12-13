"""Mandarin sports commentary. Line-local timing, cached raw takes, and a mono stem."""
import asyncio
import hashlib
import inspect
import json
import ssl
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pyloudnorm as pyln
from scipy import signal
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d

FS = 24000
PROSODY = {"setup": (15, -1), "action": (15, 2), "goal": (13, 6), "joke": (12, 2)}


def _load(path):
    """Decode with the original 24 kHz PCM settings. Keep float WAVs lossless."""
    data = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn",
        "-ac", "1", "-ar", str(FS), "-f", "f32le", "pipe:1"])
    x = np.frombuffer(data, dtype="<f4")
    if len(x) < FS * .06 or not np.isfinite(x).all() or np.max(np.abs(x)) < 1e-5:
        raise ValueError(f"Silent or invalid speech file: {path}")
    return x


async def _synthesize(tasks, cache):
    import edge_tts
    import edge_tts.communicate as service
    # Use the OS trust store, keeping host and certificate validation enabled.
    if hasattr(service, "SSL_CTX"):
        service.SSL_CTX = ssl.create_default_context()
    available = inspect.signature(edge_tts.Communicate).parameters
    options = {k: v for k, v in {"boundary": "WordBoundary", "max_retries": 0}.items()
               if k in available}
    gate = asyncio.Semaphore(3)

    async def one(path, spec):
        text, voice, rate, pitch, line_number = spec
        async with gate:
            for attempt in range(3):
                try:
                    with TemporaryDirectory(dir=cache) as tmp:
                        mp3 = Path(tmp) / "voice.mp3"
                        temp = Path(tmp) / "voice.wav"
                        req = edge_tts.Communicate(text, voice, rate=f"{rate:+d}%",
                                                   pitch=f"{pitch:+d}Hz", **options)
                        await asyncio.wait_for(req.save(str(mp3)), timeout=45)
                        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(mp3),
                                        "-ar", str(FS), "-ac", "1", str(temp)], check=True)
                        _load(temp)
                        temp.replace(path)
                        return
                except Exception as exc:
                    if attempt == 2:
                        raise RuntimeError(f"Speech line {line_number} failed ({type(exc).__name__}). "
                                           "Retry with the same work folder or provide its wav.") from None
                    await asyncio.sleep(2 ** attempt)
    await asyncio.gather(*(one(p, s) for p, s in tasks.items()))


def _pauses(raw, cap):
    rms = np.sqrt(np.maximum(1e-12, uniform_filter1d(raw * raw, round(FS * .012))))
    w = np.flatnonzero(rms > np.quantile(rms, .92) * .016)
    if not len(w):
        raise ValueError("The take has no audible samples")
    start = max(0, w[0] - int(FS * .035))
    end = min(len(raw), w[-1] + int(FS * .058))
    parts = []
    for j in np.flatnonzero(np.diff(w) > round(FS * cap) + 100):
        a, b = w[j] + round(FS * cap * .48), w[j + 1] - round(FS * cap * .52)
        ramp = np.linspace(0, 1, 90)
        parts.extend([raw[start:a], raw[a:a+90] * (1-ramp) + raw[b-90:b] * ramp])
        start = b
    return np.concatenate(parts + [raw[start:end]]).astype("f")


def _filter(x, hz, kind="bandpass", order=1):
    sos = signal.butter(order, hz, kind, fs=FS, output="sos")
    return signal.sosfilt(sos, x).astype("f")


def _level(x, target):
    level = pyln.Meter(FS).integrated_loudness(np.pad(x, (0, max(0, FS//2-len(x)))))
    if not np.isfinite(level):
        raise ValueError("Unmeasurable speech loudness")
    x *= 10 ** ((target-level) * .05)


def _shape(raw, row, size):
    kind = row.get("kind", "setup")
    fast = kind in ("goal", "action")
    strong = row.get("strong", kind == "goal")
    x = _pauses(raw, .22 if fast else (.37 if kind == "joke" else .29))
    if len(x) > size * 1.065:
        x = _pauses(raw, .148 if fast else .19)
    x = signal.resample_poly(x, 1000, 1076 if strong else (1051 if fast else 1035))
    rate = max(len(x) / size, .99 if fast else .974)
    if rate > 1.25:
        raise ValueError(f"Needs {rate:.2f}x tempo. Shorten text, increase rate or extend the slot.")
    if rate > 1 or rate < .99:
        buf = subprocess.check_output([
            "ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(FS),
            "-ac", "1", "-i", "pipe:0", "-af", f"atempo={rate:.6f}",
            "-f", "f32le", "pipe:1"], input=np.pad(x, (0, 800)).astype("<f4").tobytes())
        x = np.frombuffer(buf, dtype="<f4")[:round(len(x) / rate)]
    x = _filter(x, 77, "highpass", 2)
    x += .20 * _filter(x, [1900, 4900]) + .06 * _filter(x, [125, 290])
    _level(x, -19)
    rms = np.sqrt(np.maximum(1e-9, uniform_filter1d(x*x, round(.063*FS))))
    x *= np.clip((.13 / (.021+rms)) ** .36, .68, 1.36)
    _level(x, -18.45 + (.92 if strong else .38 if fast else -.28))
    x = .794 * np.tanh(x / .794)
    x[:168] *= np.linspace(0, 1, 168)
    x[-300:] *= np.linspace(1, 0, 300)
    align = float(row.get("align", .68 if kind == "goal" else .29))
    if not 0 <= align <= 1:
        raise ValueError("align must be in [0, 1]")
    return x, round(min((size-len(x)) * align, .29 * FS))


def render(job, base, work):
    """Render independent speech from individual files or an online voice."""
    work, base = Path(work), Path(base)
    cache = work / "voice-cache"
    cache.mkdir(parents=True, exist_ok=True)
    mix = np.zeros(round(float(job["duration"]) * FS), dtype="f")
    voice = job.get("voice", "zh-CN-YunjianNeural")
    jobs, pending, last = [], {}, 0
    for i, row in enumerate(job["lines"], 1):
        a, b = (round(float(row[key])*FS) for key in ("start", "end"))
        if not last <= a < b <= len(mix):
            raise ValueError(f"Speech line {i} overlaps or extends beyond the video")
        last = b
        kind = row.get("kind", "setup")
        if kind not in PROSODY:
            raise ValueError(f"Unknown kind in speech line {i}: {kind}")
        if row.get("wav"):
            path = base / row["wav"]
            if not path.is_file():
                raise FileNotFoundError(path)
        else:
            text = row.get("speak", row["text"]).replace("*", "").strip()
            if not text:
                raise ValueError(f"Empty speech line {i}")
            rate, pitch = PROSODY[kind]
            spec = (text, voice, round(row.get("rate", rate)), round(row.get("pitch", pitch)))
            digest = hashlib.sha256(json.dumps(spec).encode()).hexdigest()[:24]
            path = cache / (digest + ".wav")
            if not path.exists():
                pending[path] = (*spec, i)
        jobs.append((row, a, b, path))
    if not jobs:
        raise ValueError("No lines for speech")
    if pending:
        asyncio.run(_synthesize(pending, cache))
    timing = []
    for i, (row, a, b, path) in enumerate(jobs, 1):
        try:
            x, offset = _shape(_load(path), row, b-a)
        except (ValueError, subprocess.CalledProcessError) as exc:
            raise ValueError(f"Speech line {i}: {exc}") from exc
        start = a + offset
        mix[start:start+len(x)] = x
        timing.append(dict(line=i, start=start/FS, end=(start+len(x))/FS, source=str(path)))
    dest = work / "speech.wav"
    wavfile.write(dest, FS, mix)
    (work / "speech-timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
    return dest
