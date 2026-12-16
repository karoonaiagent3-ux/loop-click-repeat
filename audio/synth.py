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


GEN = {"click": click, "tick": tick, "impact": impact}


def synth(events, T, seed=1):
    rng = np.random.default_rng(seed)
    L = int(round(T * SR))
    buf = np.zeros(L)
    for e in events:
        if e["kind"] == "roll":
            buf += roll(rng, L, e.get("gain", 0.3))
            continue
        s = GEN[e["kind"]](rng, e.get("gain", 1.0))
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
