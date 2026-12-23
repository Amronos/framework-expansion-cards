"""Synthesises the soundtrack. Every hit lines up with an event in studio.py or laptop.py."""
import os
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR, LENGTH = 48000, 30.0
N = int(SR * LENGTH)
rng = np.random.default_rng(7)
dry, wet = np.zeros((N, 2)), np.zeros((N, 2))


def add(sig, at, gain=1.0, pan=0.0, send=0.15):
    i = int(at * SR)
    if i < 0:
        sig, i = sig[-i:], 0
    sig = sig[: N - i]
    st = np.stack([sig * np.cos((pan + 1) * np.pi / 4), sig * np.sin((pan + 1) * np.pi / 4)], 1) * gain
    dry[i:i + len(sig)] += st
    wet[i:i + len(sig)] += st * send


def times(d):
    return np.arange(int(d * SR)) / SR


def band(sig, lo, hi):
    f = np.fft.rfftfreq(len(sig), 1 / SR)
    s = np.fft.rfft(sig)
    s *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(s, len(sig))


def tick(freq, d=0.06):
    t = times(d)
    return np.sin(2 * np.pi * freq * t) * np.exp(-t * 90) + 0.5 * band(rng.normal(size=len(t)), 3000, 12000) * np.exp(-t * 260)


def snap(weight=1.0):
    t = times(0.25)
    body = np.sin(2 * np.pi * (150 * t + 60 * np.exp(-t * 40) / 40 * -1)) * np.exp(-t * 28)
    click = band(rng.normal(size=len(t)), 1500, 9000) * np.exp(-t * 170)
    second = np.roll(click, int(0.022 * SR)) * 0.7
    second[: int(0.022 * SR)] = 0
    return weight * body + click * 0.8 + second * 0.7


def kick():
    t = times(0.45)
    phase = 2 * np.pi * (46 * t + 110 * (1 - np.exp(-t * 32)) / 32)
    return np.tanh(1.6 * np.sin(phase) * np.exp(-t * 8.5))


def hat():
    t = times(0.05)
    return band(rng.normal(size=len(t)), 7000, 16000) * np.exp(-t * 120)


def clap():
    t = times(0.22)
    env = sum(np.where(t >= o, np.exp(-(t - o) * 45), 0) for o in (0, 0.011, 0.023))
    return band(rng.normal(size=len(t)), 900, 6000) * env * 0.5


def whoosh(d, lo=300, hi=5000):
    t = times(d)
    x = t / d
    noise = rng.normal(size=len(t))
    low, high = band(noise, lo, 1200), band(noise, 1200, hi)
    return (low * (1 - x) + high * x) * np.sin(np.pi * x ** 1.8) ** 2


def saw_note(freq, d, cutoff, attack=0.02, release=0.2):
    t = times(d)
    sig = np.zeros_like(t)
    for det in (-0.006, 0, 0.007):
        f = freq * (1 + det)
        for h in range(1, 24):
            if f * h > 9000:
                break
            sig += np.sin(2 * np.pi * f * h * t + det * 900 * h) / h / (1 + (f * h / cutoff) ** 2)
    env = np.minimum(1, t / attack) * np.minimum(1, (d - t) / release)
    return sig * env / 3


def pluck(freq, d=0.5):
    t = times(d)
    return (np.sin(2 * np.pi * freq * t) + 0.4 * np.sin(4 * np.pi * freq * t) * np.exp(-t * 9) + 0.15 * np.sin(6 * np.pi * freq * t) * np.exp(-t * 18)) * np.exp(-t * 7)


def midi(n):
    return 440 * 2 ** ((n - 69) / 12)


# ---- music, 120 BPM: Am, F, C, G three times, then F, G, C ----
LOOP = [(45, (57, 60, 64, 71)), (41, (57, 60, 65, 72)), (48, (55, 60, 64, 71)), (43, (55, 59, 62, 69))]
BARS = LOOP * 3 + [LOOP[1], LOOP[3], LOOP[2]]
BRIGHT = (400, 650, 900, 1200, 600, 1200, 900, 650, 1600, 1800, 1900, 2000, 2200, 2000, 1300)
BASS_BARS = {2, 3, 5, *range(8, 14)}
pump = np.ones(N)
kicks = [4 + 0.5 * i for i in range(9)] + [10 + 0.5 * i for i in range(7)] + [16 + 0.5 * i for i in range(25)]
for k in kicks:
    i = int(k * SR)
    t = times(0.4)[: N - i]
    pump[i:i + len(t)] = np.minimum(pump[i:i + len(t)], 0.35 + 0.65 * np.minimum(1, t / 0.28))
    add(kick(), k, 0.62, send=0.02)
music = np.zeros(N)
for b, (root, chord) in enumerate(BARS):
    at = int(b * 2 * SR)
    pad = sum(saw_note(midi(n), 2.15, BRIGHT[b], 0.08, 0.3) for n in chord) * 0.055
    music[at:at + len(pad)] += pad[: N - at]
    if b in BASS_BARS:
        for e in range(8):
            bass = saw_note(midi(root - 12), 0.23, 420, 0.005, 0.06) * 0.26
            i = at + int(e * 0.25 * SR)
            music[i:i + len(bass)] += bass[: N - i]
m = music * pump
dry += np.stack([m, m], 1)
wet += np.stack([m, np.roll(m, 300)], 1) * 0.25
arp = [0, 2, 1, 3, 2, 1, 3, 2]
for start, end, gain in ((8, 10, 0.06), (14, 16, 0.05), (18, 28, 0.075)):
    for s in range((end - start) * 4):
        t0 = start + s * 0.25
        chord = BARS[int(t0 // 2)][1]
        add(pluck(midi(chord[arp[s % 8]] + 12)), t0, gain, 0.5 * (-1) ** s, 0.5)
for start, end, gain in ((6, 8, 0.6), (10, 13, 0.8), (16, 28, 1)):
    for i in range((end - start) * 8):
        add(hat(), start + i * 0.125, gain * (0.10 if i % 4 == 2 else 0.035), 0.25, 0.05)
for t0 in (10.5, 11.5, *(16.5 + i for i in range(12))):
    add(clap(), t0, 0.22, send=0.35)

# ---- event sounds ----
scale = [81, 84, 86, 88, 91, 93, 96]


def light(at, d, gain):
    t = times(d)
    sweep = np.sin(2 * np.pi * np.cumsum(330 * 2 ** (2 * t / d)) / SR) * np.sin(np.pi * t / d) ** 2
    add(sweep, at, gain, send=0.8)


def screws(at, d):
    t = times(d)
    motor = np.sin(2 * np.pi * np.cumsum(180 + 420 * t / d) / SR) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 38 * t)))
    add(band(motor, 200, 3000) * np.sin(np.pi * t / d) ** 0.7, at, 0.07, 0.1)


add(whoosh(3.0, 200, 3000), 0, 0.2, send=0.5)
for i in range(14):
    add(tick(midi(scale[i % 7] + (12 if i > 6 else 0))), 2 + i * 0.125, 0.27 + 0.008 * i, -0.6 + i * 0.09, 0.35)
for t0, weight, g in ((3.75, 0.7, 0.34), (4.0, 1.3, 0.5), (7.0, 1.0, 0.42), (7.5, 1.0, 0.42), (8.0, 1.3, 0.5),
                      (12.0, 1.3, 0.5), (12.5, 1.3, 0.5), (13.0, 1.2, 0.42), (16.0, 1.9, 0.85), (20.0, 1.2, 0.6),
                      (21.5, 1.2, 0.6)):
    add(snap(weight), t0, g, send=0.3)
screws(12.38, 0.62)
for t0, d, g in ((8.4, 1.0, 0.3), (10.25, 1.0, 0.3), (12.95, 1.05, 0.34), (14.6, 1.1, 0.36), (23.1, 1.4, 0.26), (25.2, 0.9, 0.28)):
    add(whoosh(d), t0, g, send=0.3)
for i in range(7):
    add(snap(0.35), 17 + i * 0.25, 0.26, 0.45 - i * 0.1, 0.2)
    add(tick(midi(scale[i]), 0.12), 17 + i * 0.25, 0.13, 0.45 - i * 0.1, 0.4)
for start, end, g in ((4.0, 5.7, 0.05), (8.0, 9.3, 0.05), (21.6, 23.3, 0.07), (26.0, 27.6, 0.05), (28.0, 29.6, 0.04)):
    light(start, end - start, g)
for t0, g in ((24.0, 0.26), (25.0, 0.14), (28.0, 0.2)):
    for n, o in ((76, 0), (81, 0.09), (88, 0.18)):
        add(pluck(midi(n), 0.9), t0 + o, g, 0.1, 0.7)

# ---- reverb, tail, master ----
t = times(1.8)
out = dry.copy()
for c in range(2):
    ir = band(rng.normal(size=len(t)), 250, 6500) * np.exp(-t * 3.6)
    ir /= np.sqrt((ir ** 2).sum())
    size = N + len(ir)
    out[:, c] += np.fft.irfft(np.fft.rfft(wet[:, c], size) * np.fft.rfft(ir, size), size)[:N] * 0.8
fade = np.clip((LENGTH - np.arange(N) / SR) / 1.6, 0, 1) ** 1.5
out = np.tanh(out * 1.15) * fade[:, None]
out *= 0.89 / np.abs(out).max()
with wave.open(f"{HERE}/build/sound.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((out * 32767).astype("<i2").tobytes())
print("rms", round(float(np.sqrt((out ** 2).mean())), 3))
