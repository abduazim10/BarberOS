"""Звук тизера BarberOS (8 с): тихая подложка, щелчки слов, кисть, ручка, свист и удар на логотипе.

python audio_build.py   → assets/audio/music.wav и sfx.wav
"""

import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent / "assets" / "audio"
OUT.mkdir(parents=True, exist_ok=True)
SR = 44100
DUR = 8.0
N = int(SR * DUR)
rng = np.random.default_rng(11)


def t_(sec: float) -> np.ndarray:
    return np.arange(int(SR * sec)) / SR


def env(n: int, a: float, d: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / d)


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def place(buf: np.ndarray, sig: np.ndarray, at: float, gain: float = 1.0, pan: float = 0.0) -> None:
    i = int(at * SR)
    sig = sig[: len(buf) - i]
    buf[i : i + len(sig), 0] += sig * gain * np.sqrt(1 - pan)
    buf[i : i + len(sig), 1] += sig * gain * np.sqrt(1 + pan)


def note(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


# ---- подложка: Am – F, мягкие пэды и арпеджио; с логотипа — бочка и аккорд C ----
music = np.zeros((N, 2))
BEAT = 60 / 100
CHORDS = [[57, 60, 64], [53, 57, 60]]


def pad(freqs: list[float], sec: float) -> np.ndarray:
    t = t_(sec)
    s = np.zeros_like(t)
    for f in freqs:
        for det in (-0.1, 0.1):
            ff = f * 2 ** (det / 12)
            s += np.sin(2 * np.pi * ff * t) + 0.25 * np.sin(2 * np.pi * 2 * ff * t)
    return s * np.minimum(1, t / 0.4) * np.minimum(1, (sec - t) / 0.4) / (len(freqs) * 2)


def pluck(m: float) -> np.ndarray:
    t = t_(0.5)
    f = note(m)
    s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    return s * env(len(t), 0.004, 0.18)


for k in range(2):
    place(music, pad([note(m) for m in CHORDS[k]], 3.0), k * 2.9, 0.12)
    for j in range(8):
        place(music, pluck(CHORDS[k][[0, 1, 2, 1][j % 4]] + 12), k * 2.9 + j * BEAT / 2, 0.05, 0.3 if j % 2 else -0.3)
place(music, pad([note(m) for m in [48, 55, 64, 67]], 2.3), 5.9, 0.14)
music[-int(SR * 0.6) :] *= np.linspace(1, 0, int(SR * 0.6))[:, None]

# ---- звуки ----
sfx = np.zeros((N, 2))


def key() -> np.ndarray:
    n = rng.standard_normal(int(SR * 0.05))
    t = np.arange(len(n)) / SR
    return (0.5 * lowpass(n, 3500) + 0.5 * np.sin(2 * np.pi * 900 * t)) * env(len(n), 0.0005, 0.01)


def scratch(sec: float, rate: float, bright: float) -> np.ndarray:
    n = rng.standard_normal(int(SR * sec))
    t = np.arange(len(n)) / SR
    band = lowpass(n, bright) - lowpass(n, 700)
    strokes = 0.35 + 0.65 * np.abs(np.sin(np.pi * rate * t))  # туда-обратно кистью
    edge = np.minimum(1, t / 0.03) * np.minimum(1, (sec - t) / 0.06)
    return band * strokes * edge * 2.5


def whoosh(sec: float) -> np.ndarray:
    n = rng.standard_normal(int(SR * sec))
    t = np.arange(len(n)) / SR
    lp = lowpass(n, 3000)
    return (lp - lowpass(lp, 250)) * np.sin(np.pi * t / sec) ** 3 * 2.6


def boom() -> np.ndarray:
    t = t_(1.2)
    f = 42 + 70 * np.exp(-t * 18)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)


def chime(notes: list[int]) -> np.ndarray:
    out = np.zeros(int(SR * 2.0))
    for i, m in enumerate(notes):
        t = t_(1.6)
        f = note(m)
        s = (np.sin(2 * np.pi * f * t) + 0.2 * np.sin(2 * np.pi * 2.01 * f * t)) * env(len(t), 0.003, 0.5)
        j = int(i * 0.06 * SR)
        out[j : j + len(s)] += s[: len(out) - j]
    return out / len(notes) * 1.6


for i, at in enumerate([0.0, 0.33, 0.5, 0.83, 1.0, 1.33, 1.67, 2.0, 2.33]):
    place(sfx, key(), at, 0.35, -0.15 + 0.04 * i)
place(sfx, scratch(0.72, 11, 5200), 3.0, 0.32, 0.1)   # кисть зачёркивает «вы»
place(sfx, scratch(0.45, 7, 7000), 3.75, 0.16, 0.15)  # ручка пишет «мы»
place(sfx, whoosh(0.4), 5.62, 0.5)
place(sfx, boom(), 6.0, 0.6)
place(sfx, chime([72, 79, 84]), 6.02, 0.3)


def write(path: Path, x: np.ndarray) -> None:
    peak = float(np.max(np.abs(x)))
    if peak > 0.89:
        x = x / peak * 0.89
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print(path.name, f"peak {peak:.2f}")


write(OUT / "music.wav", music / np.max(np.abs(music)) * 0.55)
write(OUT / "sfx.wav", sfx)
