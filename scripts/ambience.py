"""Place confirmed crowd passages and optional, deterministic accents. All times in seconds."""
from pathlib import Path
import subprocess

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

FS = 24000


def _read(path, start, duration):
    """Seek only within an explicitly chosen audio source. Never unmute clips implicitly."""
    if start < 0 or duration <= 0:
        raise ValueError(f"Invalid crowd passage: {start}, {duration}")
    raw = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-ss", str(start), "-i", str(path),
        "-t", str(duration), "-map", "0:a:0", "-ac", "2", "-ar", str(FS),
        "-f", "f32le", "pipe:1",
    ])
    x = np.frombuffer(raw, dtype="<f4").reshape(-1, 2)
    if len(x) < max(1, round((duration - .025) * FS)):
        raise ValueError(f"Crowd passage runs past {path.name}: {start} + {duration}")
    return x


def _band(x, lo, hi):
    sos = butter(2, (lo, hi), btype="bandpass", fs=FS, output="sos")
    return sosfilt(sos, x, axis=0).astype("f")


def _level(x, db):
    power = np.mean(x ** 2)
    if not np.isfinite(power) or power < 1e-11:
        raise ValueError("Silent or invalid crowd passage. Choose a different interval.")
    return x * (10 ** (db / 20) / np.sqrt(power + 1e-12))


def _fade(x, attack=.02, release=.045):
    y = x.copy()
    for view, seconds in [(y, attack), (y[::-1], release)]:
        n = min(round(seconds * FS), len(y))
        window = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
        view[:n] *= window if y.ndim == 1 else window[:, None]
    return y


def _delay(x, seconds):
    return np.r_[np.zeros(round(seconds * FS)), x][:len(x)]


def _place(dst, x, at):
    p = round(FS * at)
    i, j = max(0, p), min(len(dst), p + len(x))
    if j > i:
        dst[i:j] += x[i - p:j - p]


def _effects(cfg, goals, dst):
    rng = np.random.default_rng(1209)
    def noise(t, lo, hi):
        return _band(rng.standard_normal(len(t)), lo, hi)
    def time(seconds):
        return np.arange(round(seconds * FS)) / FS
    def place_mono(x, level, at):
        _place(dst, _level(x, level)[:, None], at)
    for at in cfg.get("sweeps", []):
        t = time(.27)
        y = (noise(t, 200, 2800) + .3 * noise(t, 69, 530)) * np.exp(-((t - .27 * .68) / (.21 * .27)) ** 2)
        z = _level(_fade(y, .03, .045), -33 if at > 6 else -31)
        _place(dst, np.column_stack((z, _delay(z, .012))), at - .27 * .69)
    for at in cfg.get("impacts", [g["time"] for g in goals]):
        t = time(.33)
        y = .99 * np.sin(2 * np.pi * (50*t + 1.33*(1 - np.exp(-58*t))))
        y += .18 * noise(t, 380, 2800) * np.exp(-78*t)
        place_mono(_fade(y * np.exp(-16*t), .001, .04), -30, at)
    for at in cfg.get("taps", []):
        t = time(.137)
        y = noise(t, 250, 1800)*.63 + np.sin(2*np.pi*130*t) + noise(t, 2300, 4900)*.15
        place_mono(_fade(y * np.exp(-38*t), .001, .05), -32.6, at)
    for at in cfg.get("alarm", []):
        t = time(.092)
        y = np.sin(2*np.pi*1050*t) + .32*np.sin(2*np.pi*2100*t)
        place_mono(_fade(y, .006, .019), -34 if at < 1 else -38, at)
    for at in cfg.get("posts", []):
        t = time(.32)
        y = np.sin(2*np.pi*425*t) + .39*np.sin(2*np.pi*1072*t) + .21*np.sin(2*np.pi*2061*t)
        place_mono(_fade(y * np.exp(-16*t), .001, .08), -34, at)


def render(job, base, work) -> Path:
    """Build work/stadium.wav from 'ambience' selections. No speech or music."""
    cfg = job.get("ambience") or {}
    n = round(FS * job["duration"])
    bed = np.zeros((n, 2), dtype="f")
    if cfg.get("bed"):
        source = Path(base) / cfg["bed"]
        if "cuts" in cfg:
            for at, start, duration, db in cfg["cuts"]:
                x = _read(source, start, duration)[:, 0]
                left = _level(_band(x, 65, 9170), db)
                y = np.column_stack([.83*left + .25*_delay(left, s) for s in (.011, .019)])
                _place(bed, _fade(y, .134, .134), at)
        else:
            start = float(cfg.get("start", 0))
            if "end" not in cfg or cfg["end"] - start < .5:
                raise ValueError("Select an explicit clean ambience.start/end interval of at least 0.5 s")
            y = _read(source, start, cfg["end"] - start)
            y = _level(_band(y, 65, 9170), cfg.get("level", -31))
            overlap = round(.134 * FS)
            y = _fade(y, .134, .134)
            for i in range(0, n, len(y) - overlap):
                _place(bed, y, i / FS)
            bed = _fade(bed, .005, .085)
    elif cfg.get("cuts"):
        raise ValueError("ambience.cuts requires ambience.bed")
    for at, start, duration, db in cfg.get("cheers", []):
        y = _read(Path(base) / cfg["cheer_file"], start, duration)
        y = _fade(_level(_band(y, 90, 8400), db), .17, min(.73, duration * .35))
        y[:, 1] = .75*y[:, 1] + .35*_delay(y[:, 1], .027)
        _place(bed, y, at)
    fx = np.zeros_like(bed)
    _effects(cfg, job.get("goals", []), fx)
    result = bed + cfg.get("fx_gain", .79) * fx
    out = Path(work) / "stadium.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(out, FS, result.astype("float32"))
    return out
