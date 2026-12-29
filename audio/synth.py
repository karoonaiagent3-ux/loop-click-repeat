"""Loop-exact sound design, synthesised from scratch (no third-party samples).

Every sound is added into a circular buffer whose length is exactly one loop
(T * 48000 samples), so tails that run past the end wrap to the start. The
audio therefore loops with no click at the seam, and stays in sync with the
picture loop.

usage: python synth.py events.json out.wav [--seed 1]
"""
import argparse
import json
import wave

import numpy as np

SR = 48000


def _env(n, attack, decay):
    t = np.arange(n) / SR
    a = np.minimum(t / max(attack, 1e-4), 1.0)
    return a * np.exp(-t / decay)


def click(rng, gain):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    f = rng.uniform(2600, 3400)
    body = np.sin(2 * np.pi * f * t) * _env(n, 0.0005, 0.012)
    body += 0.5 * np.sin(2 * np.pi * f * 1.51 * t) * _env(n, 0.0003, 0.007)
    noise = rng.standard_normal(n) * _env(n, 0.0002, 0.003) * 0.5
    return gain * 0.55 * (body + noise)


def tick(rng, gain):
    n = int(0.05 * SR)
    t = np.arange(n) / SR
    f = rng.uniform(1700, 2100)
    return gain * 0.35 * np.sin(2 * np.pi * f * t) * _env(n, 0.0005, 0.008)


def impact(rng, gain):
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    f0 = rng.uniform(85, 110)
    sweep = f0 * (1 + 0.8 * np.exp(-t / 0.02))
    phase = 2 * np.pi * np.cumsum(sweep) / SR
    thump = np.sin(phase) * _env(n, 0.002, 0.07)
    knock = np.sin(2 * np.pi * 420 * t) * _env(n, 0.001, 0.025) * 0.5
    noise = np.convolve(rng.standard_normal(n), np.ones(24) / 24, mode="same") * _env(n, 0.001, 0.02)
    return gain * 0.8 * (thump + knock + noise * 0.8)


def roll(rng, L, gain):
    """Periodic rolling rumble: random spectrum on bins of period L, so it loops exactly."""
    spec = np.zeros(L // 2 + 1, complex)
    freqs = np.fft.rfftfreq(L, 1 / SR)
    band = (freqs > 60) & (freqs < 900)
    shape = np.exp(-((np.log(freqs[band] + 1) - np.log(220)) ** 2) / 0.6)
    spec[band] = shape * np.exp(1j * rng.uniform(0, 2 * np.pi, band.sum()))
    x = np.fft.irfft(spec, n=L)
    x /= np.abs(x).max() + 1e-9
    # gentle periodic amplitude wobble (2 cycles per loop) to feel like motion
    ph = np.arange(L) / L
    x *= 0.75 + 0.25 * np.cos(2 * np.pi * 2 * ph)
    return gain * 0.22 * x


def _noise_band(rng, n, lo, hi):
    spec = np.fft.rfft(rng.standard_normal(n))
    fr = np.fft.rfftfreq(n, 1 / SR)
    spec[(fr < lo) | (fr > hi)] = 0
    x = np.fft.irfft(spec, n=n)
    return x / (np.abs(x).max() + 1e-9)


def wood(rng, gain, f=400):
    """Knock with its energy at 200-2000 Hz, so a phone speaker plays it."""
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) * _env(n, 0.001, 0.05)
    x += 0.5 * np.sin(2 * np.pi * f * 2.76 * t) * _env(n, 0.0005, 0.02)
    x += 0.5 * _noise_band(rng, n, 300, 4000) * _env(n, 0.0004, 0.008)
    return gain * 0.55 * x


def slide(rng, gain, dur=0.6):
    n = int(dur * SR)
    u = np.arange(n) / n
    return gain * 0.32 * _noise_band(rng, n, 350, 2400) * np.sin(np.pi * u) ** 2


def pop(rng, gain, f=500):
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(f * (1 + 1.2 * np.minimum(t / 0.05, 1))) / SR
    return gain * 0.6 * np.sin(ph) * _env(n, 0.002, 0.035)


def chime(rng, gain, f=1000):
    n = int(1.3 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) * _env(n, 0.002, 0.32) + 0.35 * np.sin(2 * np.pi * f * 2.0 * t) * _env(n, 0.002, 0.15)
    return gain * 0.4 * x


def clink(rng, gain, f=1800):
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * k * t) * _env(n, 0.0005, d)
            for (k, a, d) in ((1, 1, 0.12), (1.58, 0.6, 0.08), (2.71, 0.35, 0.04)))
    return gain * 0.35 * x


def crack(rng, gain):
    n = int(0.4 * SR)
    x = np.zeros(n)
    for k in range(9):
        i = int(rng.uniform(0, 0.22) * SR)
        m = int(0.03 * SR)
        x[i:i + m] += rng.uniform(0.4, 1) * _noise_band(rng, m, 1500, 9000) * _env(m, 0.0002, 0.005)
    return gain * 0.6 * x


def shatter(rng, gain):
    n = int(1.6 * SR)
    x = _noise_band(rng, n, 1800, 12000) * _env(n, 0.0005, 0.09)
    for k in range(38):
        i = int(min(rng.exponential(0.28), 1.0) * SR)
        c = clink(rng, rng.uniform(0.3, 0.9), rng.uniform(1800, 5200))
        m = min(len(c), n - i)
        x[i:i + m] += c[:m]
    return gain * 0.6 * x


def rise(rng, gain, dur=1.0, f=220):
    """Soft tone that climbs an octave: tension before a drop."""
    n = int(dur * SR)
    u = np.arange(n) / n
    ph = 2 * np.pi * np.cumsum(f * 2 ** u) / SR
    return gain * 0.22 * (np.sin(ph) + 0.4 * np.sin(2 * ph)) * u ** 1.5 * np.minimum((1 - u) / 0.06, 1)


def pad(rng, L, gain, f=196):
    """Quiet open chord under the whole clip; whole cycles per loop, so it has no seam."""
    T = L / SR
    ph = np.arange(L) / L
    x = np.zeros(L)
    for k, a in ((1, 1.0), (1.5, 0.7), (2, 0.6), (3, 0.3)):
        cyc = round(f * k * T)
        x += a * np.sin(2 * np.pi * cyc * ph) * (0.7 + 0.3 * np.sin(2 * np.pi * (2 * ph + rng.uniform())))
    return gain * 0.055 * x


GEN = {"click": click, "tick": tick, "impact": impact, "wood": wood, "slide": slide, "pop": pop, "chime": chime,
       "clink": clink, "crack": crack, "shatter": shatter, "rise": rise}


def synth(events, T, seed=1):
    rng = np.random.default_rng(seed)
    L = int(round(T * SR))
    buf = np.zeros(L)
    for e in events:
        if e["kind"] == "roll":
            buf += roll(rng, L, e.get("gain", 0.3))
            continue
        if e["kind"] == "pad":
            buf += pad(rng, L, e.get("gain", 0.5), e.get("f", 196))
            continue
        s = GEN[e["kind"]](rng, e.get("gain", 1.0), **{k: e[k] for k in ("f", "dur") if k in e})
        start = int(round(e["t"] * SR)) % L
        idx = (start + np.arange(len(s))) % L         # circular add: tails wrap to the start
        np.add.at(buf, idx, s)
    buf -= buf.mean()
    # loudness: bring RMS to about -19 dBFS, then a soft limiter keeps peaks under -1 dBFS.
    # Both are per-sample/global operations, so the circular seam stays continuous.
    rms = np.sqrt((buf ** 2).mean()) + 1e-9
    buf *= 10 ** (-19 / 20) / rms
    ceiling = 10 ** (-1 / 20)
    buf = ceiling * np.tanh(buf / ceiling)
    # slight stereo width via a 0.4 ms circular delay on the right channel
    d = int(0.0004 * SR)
    right = np.roll(buf, d)
    return np.stack([buf, right], axis=1)


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("events")
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    ev = json.load(open(a.events))
    T = ev["N"] / ev["fps"]
    write_wav(a.out, synth(ev["events"], T, a.seed))


if __name__ == "__main__":
    main()
