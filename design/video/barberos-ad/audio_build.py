"""Синтез звука для ролика BarberOS: музыкальная подложка и звуки действий (детерминированно, numpy).

python audio_build.py <папка assets/audio>
"""

import sys
import wave
from pathlib import Path

import numpy as np

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
SR = 44100
DUR = 32.0
N = int(SR * DUR)
rng = np.random.default_rng(7)


def t_(sec: float) -> np.ndarray:
    return np.arange(int(SR * sec)) / SR


def env(n: int, a: float, d: float) -> np.ndarray:
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / d)
    return e


def place(buf: np.ndarray, sig: np.ndarray, at: float, gain: float = 1.0, pan: float = 0.0) -> None:
    i = int(at * SR)
    if i >= len(buf):
        return
    sig = sig[: len(buf) - i]
    left, right = np.sqrt(0.5 * (1 - pan)), np.sqrt(0.5 * (1 + pan))
    buf[i : i + len(sig), 0] += sig * gain * left * 1.41
    buf[i : i + len(sig), 1] += sig * gain * right * 1.41


def note(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


# ---------------- музыка: 112 BPM, Am – F – C – G, тёплые пэды, саб, бочка, хэт ----------------
BPM = 112
BEAT = 60 / BPM
BAR = BEAT * 4
music = np.zeros((N, 2))
CHORDS = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # Am F C G
BASS = [45, 41, 36, 43]


def pad(freqs: list[float], sec: float) -> np.ndarray:
    t = t_(sec)
    s = np.zeros_like(t)
    for f in freqs:
        for det in (-0.12, 0.12):
            ff = f * 2 ** (det / 12)
            s += np.sin(2 * np.pi * ff * t) + 0.3 * np.sin(2 * np.pi * 2 * ff * t)
    e = np.minimum(1, t / 0.35) * np.minimum(1, (sec - t) / 0.4)
    return s * e / (len(freqs) * 2)


def kick() -> np.ndarray:
    t = t_(0.35)
    f = 48 + 90 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 9)


def hat() -> np.ndarray:
    n = rng.standard_normal(int(SR * 0.06))
    n = n - lowpass(n, 6000)
    return n * env(len(n), 0.001, 0.018)


def clap() -> np.ndarray:
    n = rng.standard_normal(int(SR * 0.18))
    n = lowpass(n - lowpass(n, 900), 5000)
    return n * env(len(n), 0.002, 0.05)


def pluck(m: float, sec: float = 0.45) -> np.ndarray:
    t = t_(sec)
    f = note(m)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    return s * env(len(t), 0.004, 0.16)


ARP = [0, 1, 2, 1, 2, 1, 0, 1]
bar = 0
start = 0.0
while start < DUR:
    k = bar % 4
    ch = [note(m) for m in CHORDS[k]]
    place(music, pad(ch, BAR + 0.3), start, 0.10)
    bt = t_(BAR)
    bass = np.sin(2 * np.pi * note(BASS[k]) * bt) * np.minimum(1, bt / 0.02) * np.minimum(1, (BAR - bt) / 0.05)
    place(music, bass, start, 0.16)
    intro = start < 3.0  # хук: без бочки, только пэд и арпеджио
    for b in range(4):
        at = start + b * BEAT
        if not intro:
            place(music, kick(), at, 0.55)
            if b in (1, 3):
                place(music, clap(), at, 0.10)
        place(music, hat(), at + BEAT / 2, 0.10, 0.3)
    for j in range(8):
        m = CHORDS[k][ARP[j]] + 12
        place(music, pluck(m), start + j * BEAT / 2, 0.055, -0.3 if j % 2 else 0.3)
    bar += 1
    start += BAR

# мягкое затухание в конце
fade = np.ones(N)
fs = int(SR * 2.5)
fade[-fs:] = np.linspace(1, 0, fs)
music *= fade[:, None]
music[: int(SR * 0.05)] *= np.linspace(0, 1, int(SR * 0.05))[:, None]

# ---------------- звуки действий ----------------
sfx = np.zeros((N, 2))


def ping(f: float = 1568) -> np.ndarray:
    t = t_(0.5)
    s = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 1.5 * t) * np.exp(-t * 20)
    return s * env(len(t), 0.002, 0.12)


def tap() -> np.ndarray:
    t = t_(0.06)
    n = rng.standard_normal(len(t))
    s = 0.6 * np.sin(2 * np.pi * 1900 * t) + 0.4 * lowpass(n, 4000)
    return s * env(len(t), 0.0008, 0.012)


def whoosh(sec: float = 0.45, rise: bool = True) -> np.ndarray:
    n = rng.standard_normal(int(SR * sec))
    t = np.arange(len(n)) / SR
    lp = lowpass(n, 2500)
    shape = np.sin(np.pi * t / sec) ** 2
    if not rise:
        shape = shape[::-1]
    return (lp - lowpass(lp, 300)) * shape * 2.2


def pop() -> np.ndarray:
    t = t_(0.18)
    f = 380 + 520 * np.exp(-t * 30)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * env(len(t), 0.002, 0.05)


def chime(notes: list[int]) -> np.ndarray:
    out = np.zeros(int(SR * 2.2))
    for i, m in enumerate(notes):
        t = t_(1.8)
        f = note(m)
        s = (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2.01 * f * t)) * env(len(t), 0.003, 0.55)
        j = int(i * 0.09 * SR)
        out[j : j + len(s)] += s[: len(out) - j]
    return out / len(notes) * 1.6


def tick() -> np.ndarray:
    t = t_(0.025)
    return np.sin(2 * np.pi * 3200 * t) * env(len(t), 0.0005, 0.006)


# хук: уведомления, бейдж, вылет
for i in range(4):
    place(sfx, ping(1568 if i % 2 == 0 else 1760), 0.3 + i * 0.42, 0.22, -0.2 + i * 0.13)
place(sfx, pop(), 2.55, 0.5)
place(sfx, whoosh(0.6), 2.75, 0.35)
place(sfx, chime([69, 76, 81]), 3.62, 0.35)  # логотип

# переходы между сценами (телефон уезжает и приезжает)
for at in [4.62, 9.38, 13.38, 16.92, 20.58, 24.18, 27.55]:
    place(sfx, whoosh(0.42), at, 0.28)

# касания
for at in [4.7 + 0.85, 4.7 + 1.7, 4.7 + 2.55, 4.7 + 3.0, 9.5 + 2.0, 17.0 + 1.8]:
    place(sfx, tap(), at, 0.55)
# всплывающие карточки
for at in [4.7 + 3.3, 9.5 + 0.95, 13.5 + 0.6, 13.5 + 1.05, 17.0 + 0.9, 20.7 + 0.8]:
    place(sfx, pop(), at, 0.38)
# ответы бота
for at in [9.5 + 2.75, 17.0 + 2.5]:
    place(sfx, ping(1318), at, 0.16)
place(sfx, ping(1568), 13.5 + 0.6, 0.16)  # уведомление о новой записи
# пилюли
for at in [4.7 + 3.6, 9.5 + 2.95, 17.0 + 2.75]:
    place(sfx, pop(), at, 0.22)
# счётчик денег
for j in range(16):
    place(sfx, tick(), 20.7 + 1.0 + j * 0.07 * (1 + j * 0.06), 0.18)
place(sfx, chime([76, 81]), 20.7 + 2.15, 0.22)
# колесо
for j in range(4):
    place(sfx, tick(), 24.3 + 0.55 + (j + 1) * 0.6, 0.3)
# финал
place(sfx, chime([69, 73, 76, 81]), 27.7, 0.45)
place(sfx, pop(), 27.7 + 0.85, 0.3)
place(sfx, pop(), 27.7 + 1.05, 0.25)


def write(path: Path, x: np.ndarray) -> None:
    peak = np.max(np.abs(x))
    if peak > 0.98:
        x = x / peak * 0.98
    data = (x * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    print(path.name, f"peak {peak:.2f}")


write(OUT / "music.wav", music)
write(OUT / "sfx.wav", sfx)
