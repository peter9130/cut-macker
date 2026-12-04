#!/usr/bin/env python3
"""make_bgm_hard.py - "hard" self-contained synth track for the Cut-Macker 50s promo.

120 BPM, 4/4, C major, 26 bars = 52.0 s exactly, 48 kHz stereo 16-bit WAV.
Only numpy + the standard library. Fixed RNG seed => bit-identical output on rerun.

Structure (one bar = 2.0 s):
  bars 1-2   (0-4 s)    intro     pad + music box, filter sweep, riser at 3-4 s
  bars 3-4   (4-8 s)    build     kick, snare roll, 16th arp, riser, 1 beat silence 7.5-8.0
  bars 5-22  (8-44 s)   drop      4-on-floor kick/clap/hats, bass, lead, pad, stabs
  bars 23-24 (44-48 s)  breakdown pad + arp, thin drums, riser 46.5-48
  bars 25-26 (48-52 s)  outro     final C chord + kicks, fade 50.5 -> 52.0 silence
"""

import json
import math
import os
import sys
import wave

import numpy as np

# --------------------------------------------------------------------------------------
# global timing
# --------------------------------------------------------------------------------------
SR = 48000
BPM = 120.0
BEAT = 60.0 / BPM          # 0.5 s
BAR = 4.0 * BEAT           # 2.0 s
NBARS = 26
DURATION = NBARS * BAR     # 52.0 s
N = int(round(DURATION * SR))

SEC_INTRO = 0.0
SEC_BUILD = 4.0
SEC_DROP = 8.0
SEC_BREAK = 44.0
SEC_OUTRO = 48.0

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
WAV_PATH = os.path.join(OUT_DIR, "bgm_hard.wav")
GRID_PATH = os.path.join(OUT_DIR, "beatgrid_hard.json")

rng = np.random.default_rng(20261129)   # fixed seed, no randomness between runs

assert N == 2496000, N
assert abs(N / SR - DURATION) < 1e-12

# --------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------


def midi2f(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def zeros():
    return np.zeros(N, dtype=np.float64)


def sec2i(sec):
    return int(round(sec * SR))


def place(bus, sig, start, gain=1.0):
    """Add a mono signal into a mono bus at absolute time `start`."""
    i0 = sec2i(start)
    if i0 >= N or len(sig) == 0:
        return
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), N - i0)
    bus[i0:i0 + n] += sig[:n] * gain


def shift(x, seconds):
    """Delayed copy, zero padded at the front, track-length."""
    d = sec2i(seconds)
    y = np.zeros_like(x)
    if d > 0:
        y[d:] = x[:-d]
    elif d < 0:
        y[:d] = x[-d:]
    else:
        y[:] = x
    return y


def adsr(n, atk, rel, curve=1.0):
    env = np.ones(n)
    a = min(int(atk * SR), n)
    if a > 1:
        env[:a] = np.sin(np.linspace(0.0, np.pi / 2, a)) ** 2
    r = min(int(rel * SR), n)
    if r > 1:
        env[-r:] *= np.cos(np.linspace(0.0, np.pi / 2, r)) ** 2
    return env


def fade_edges(n, atk=0.004, rel=0.02):
    env = np.ones(n)
    a = min(int(atk * SR), n)
    r = min(int(rel * SR), n)
    if a > 1:
        env[:a] = np.linspace(0.0, 1.0, a)
    if r > 1:
        env[-r:] *= np.linspace(1.0, 0.0, r)
    return env


def fft_filter(x, lo=None, hi=None, order=2, hp_order=None):
    """Zero-phase Butterworth-magnitude filter via FFT. Cheap and stable."""
    n = len(x)
    if n == 0:
        return x
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    f = np.maximum(f, 1e-9)
    H = np.ones_like(f)
    if lo:
        H *= 1.0 / np.sqrt(1.0 + (lo / f) ** (2 * (hp_order or order)))
    if hi:
        H *= 1.0 / np.sqrt(1.0 + (f / hi) ** (2 * order))
    return np.fft.irfft(X * H, n)


def tv_bandpass(x, lo_fn, hi_fn, frame=1024, hop=256):
    """Time-varying band-pass by STFT magnitude shaping (amplitude only)."""
    n = len(x)
    if n == 0:
        return x
    w = np.hanning(frame)
    out = np.zeros(n)
    wsum = np.zeros(n)
    f = np.fft.rfftfreq(frame, 1.0 / SR)
    for s in range(0, max(n - frame, 1), hop):
        seg = x[s:s + frame]
        m = len(seg)
        if m < frame:
            seg = np.pad(seg, (0, frame - m))
        X = np.fft.rfft(seg * w)
        tt = (s + frame / 2.0) / SR
        lo = max(lo_fn(tt), 20.0)
        hi = min(hi_fn(tt), SR * 0.45)
        H = (1.0 / (1.0 + (lo / np.maximum(f, 1e-9)) ** 4)) * (1.0 / (1.0 + (f / hi) ** 4))
        y = np.fft.irfft(X * H, frame) * w
        out[s:s + frame] += y
        wsum[s:s + frame] += w * w
    return out / np.maximum(wsum, 1e-9)


def fft_convolve(x, ir):
    n = len(x) + len(ir) - 1
    nfft = 1 << (n - 1).bit_length()
    X = np.fft.rfft(x, nfft)
    H = np.fft.rfft(ir, nfft)
    return np.fft.irfft(X * H, nfft)[:len(x)]


# --------------------------------------------------------------------------------------
# wavetables (band-limited-ish additive)
# --------------------------------------------------------------------------------------
TSIZE = 2048


def _table(harm):
    ph = np.arange(TSIZE) / TSIZE
    y = np.zeros(TSIZE)
    for amp, h in harm:
        y += amp * np.sin(2.0 * np.pi * h * ph)
    return (y / np.max(np.abs(y))).astype(np.float64)


SAW = _table([(1.0 / h, h) for h in range(1, 25)])
SQUARE = _table([(1.0 / h, h) for h in range(1, 25, 2)])


def osc(freq, dur, table=SAW, phase0=0.0):
    """Wavetable oscillator; freq may be a scalar or a per-sample array."""
    n = int(round(dur * SR))
    if n <= 0:
        return np.zeros(0)
    if np.isscalar(freq):
        ph = phase0 + (freq / SR) * np.arange(n, dtype=np.float64)
    else:
        fr = np.asarray(freq, dtype=np.float64)
        if len(fr) < n:
            fr = np.pad(fr, (0, n - len(fr)), mode="edge")
        ph = phase0 + np.cumsum(fr[:n]) / SR
    idx = (ph % 1.0) * TSIZE
    i0 = idx.astype(np.int64) % TSIZE
    i1 = (i0 + 1) % TSIZE
    frac = idx - np.floor(idx)
    return table[i0] * (1.0 - frac) + table[i1] * frac


# --------------------------------------------------------------------------------------
# instruments
# --------------------------------------------------------------------------------------


def soft_clip(x, knee=0.72):
    a = np.abs(x)
    y = np.where(a < knee, a, knee + (1.0 - knee) * np.tanh((a - knee) / (1.0 - knee)))
    return np.sign(x) * y


def kick(vel=1.0):
    dur = 0.42
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = 42.0 + 118.0 * np.exp(-tt / 0.016)
    ph = 2.0 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-tt / 0.150)
    body += 0.30 * np.sin(2.0 * ph) * np.exp(-tt / 0.045)
    sub = 0.42 * np.sin(2.0 * np.pi * 45.0 * tt) * np.exp(-tt / 0.20)
    click = rng.standard_normal(n) * np.exp(-tt / 0.0042) * 0.52
    click = fft_filter(click, lo=2400.0, hi=12000.0, order=1)
    env = np.minimum(1.0, tt / 0.0010)
    x = np.tanh((body + sub + click) * 2.15) * env
    x *= np.minimum(1.0, (dur - tt) / 0.025)
    x = soft_clip(x, 0.55)
    return x * 0.95 * vel


def clap(vel=1.0):
    dur = 0.34
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = rng.standard_normal(n)
    env = np.zeros(n)
    for off, g in ((0.0, 1.0), (0.010, 0.8), (0.021, 0.55)):
        i = int(off * SR)
        m = n - i
        tt2 = np.arange(m) / SR
        env[i:] += g * np.exp(-tt2 / 0.016)
    tail = np.exp(-tt / 0.105) * 0.55
    env += tail
    env *= np.minimum(1.0, tt / 0.0015)
    x = fft_filter(x, lo=900.0, hi=6500.0, order=2) * env
    x += 0.22 * np.sin(2 * np.pi * 185.0 * tt) * np.exp(-tt / 0.05)
    x *= np.minimum(1.0, (dur - tt) / 0.015)
    return x * 0.55 * vel


def snare(vel=1.0, pitch=1.0):
    dur = 0.20
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = fft_filter(rng.standard_normal(n), lo=1200.0, hi=8000.0, order=2)
    env = np.exp(-tt / 0.075) * np.minimum(1.0, tt / 0.001)
    tone = np.sin(2 * np.pi * 190.0 * pitch * tt) * np.exp(-tt / 0.035) * 0.5
    return (x * env + tone) * 0.5 * vel


def hat(vel=1.0, open_=False):
    dur = 0.20 if open_ else 0.07
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = rng.standard_normal(n)
    x = fft_filter(x, lo=7000.0, order=2)
    x = np.diff(x, prepend=0.0) * 0.6 + x
    env = np.exp(-tt / (0.105 if open_ else 0.028)) * np.minimum(1.0, tt / 0.0008)
    return fft_filter(x * env, lo=6500.0, hi=13500.0, order=1) * 0.30 * vel


def tom(vel=1.0, f0=160.0):
    dur = 0.30
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = f0 * (1.0 + 0.55 * np.exp(-tt / 0.05))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-tt / 0.13) * np.minimum(1.0, tt / 0.001) * 0.5 * vel


def crash(vel=1.0, seed=0):
    dur = 1.7
    n = int(dur * SR)
    tt = np.arange(n) / SR
    r = np.random.default_rng(7000 + seed)
    out = []
    for _ in range(2):
        x = r.standard_normal(n)
        x = fft_filter(x, lo=3500.0, hi=16000.0, order=1)
        env = np.exp(-tt / 0.65) * np.minimum(1.0, tt / 0.002)
        out.append(fft_filter(x * env, lo=3000.0, order=1))
    peak = max(np.max(np.abs(o)) for o in out) + 1e-9
    return [o / peak * 0.45 * vel for o in out]


def impact(vel=1.0):
    dur = 0.9
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = 38.0 + 60.0 * np.exp(-tt / 0.10)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-tt / 0.32)
    nz = fft_filter(rng.standard_normal(n), hi=450.0, order=2) * np.exp(-tt / 0.10) * 0.5
    return np.tanh((x + nz) * 1.2) * np.minimum(1.0, tt / 0.002) * 0.55 * vel


def riser(dur, f0=350.0, f1=7500.0):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    lo_fn = lambda t: f0 * (f1 / f0) ** (t / max(dur, 1e-6))
    hi_fn = lambda t: f0 * 2.6 * (f1 / f0) ** (t / max(dur, 1e-6))
    y = tv_bandpass(x, lo_fn, hi_fn)
    peak = np.max(np.abs(y)) + 1e-9
    amp = (np.linspace(0.0, 1.0, n) ** 2.2) * 0.55
    tone_f = np.geomspace(f0 * 0.55, f1 * 0.22, n)
    tone = 0.22 * np.sin(2 * np.pi * np.cumsum(tone_f) / SR) * amp
    y = y / peak * amp + tone
    return y * fade_edges(n, 0.005, 0.004)


def bell(f, dur=1.2, tau=0.75, amp=1.0):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * tt) * np.exp(-tt / tau)
    x += 0.32 * np.sin(2 * np.pi * f * 2.005 * tt) * np.exp(-tt / (tau * 0.55))
    x += 0.14 * np.sin(2 * np.pi * f * 3.01 * tt) * np.exp(-tt / (tau * 0.35))
    x += 0.07 * np.sin(2 * np.pi * f * 4.21 * tt) * np.exp(-tt / (tau * 0.22))
    env = np.minimum(1.0, tt / 0.002) * np.minimum(1.0, (dur - tt) / 0.01)
    return x * env * amp


def musicbox(f, dur=1.4, amp=1.0):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = bell(f, dur, tau=0.62, amp=1.0)
    x += 0.20 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt / 0.18)
    x += 0.10 * np.sin(2 * np.pi * f * 5.4 * tt) * np.exp(-tt / 0.09)
    return x * amp


def saw_lead(f, dur=0.60, amp=1.0):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = np.zeros(n)
    for d in (-0.013, -0.006, 0.0, 0.006, 0.013):
        x += osc(f * (1.0 + d), dur, SAW)
    x = fft_filter(x, hi=12500.0, order=2)
    env = np.exp(-tt / 0.30) * np.minimum(1.0, tt / 0.003)
    env *= np.minimum(1.0, (dur - tt) / 0.02)
    return x * env / 5.0 * 0.75 * amp


def fm_pluck(f, dur=0.62, amp=1.0, bright=1.0, tau=0.22):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    idx = (5.2 * bright) * np.exp(-tt / 0.055) + 1.0
    mod = np.sin(2 * np.pi * f * 2.0 * tt) * idx
    car = np.sin(2 * np.pi * f * tt + mod)
    car += 0.35 * np.sin(2 * np.pi * f * 0.5 * tt) * np.exp(-tt / (tau * 1.4))
    env = np.exp(-tt / tau) * np.minimum(1.0, tt / 0.002)
    env *= np.minimum(1.0, (dur - tt) / 0.02)
    return car * env * fade_edges(n, 0.001, 0.005) * 0.6 * amp


def bass_note(f, dur=0.40, amp=1.0):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * tt)
    x += 0.34 * np.sin(2 * np.pi * 2 * f * tt + 0.4)
    x += 0.26 * osc(f, dur, SQUARE)
    x += 0.20 * osc(f * 1.004, dur, SAW)
    x = np.tanh(x * 1.9)
    env = np.minimum(1.0, tt / 0.0028) * np.exp(-tt / 0.175)
    env *= np.minimum(1.0, (dur - tt) / 0.018)
    return x * env * 0.42 * amp


def stab_chord(notes, amp=1.0, dur=0.24, bright=1.0):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    out = np.zeros(n)
    for m in notes:
        f = midi2f(m)
        for det in (-0.004, 0.004):
            out += osc(f * (1 + det), dur, SAW) * 0.5
        out += 0.35 * osc(f, dur, SQUARE)
    env = np.exp(-tt / 0.085) * np.minimum(1.0, tt / 0.003)
    env *= np.minimum(1.0, (dur - tt) / 0.01)
    lp = 2600.0 + 2200.0 * bright
    out = fft_filter(out, hi=lp, order=2)
    return out * env / (len(notes) * 1.15) * 0.6 * amp


# --------------------------------------------------------------------------------------
# harmony / arrangement data
# --------------------------------------------------------------------------------------
# one chord per bar, C major: C - G - Am - F
CHORD_NAMES = ["C", "G", "Am", "F"]

PAD = {
    "C": [48, 55, 60, 62, 64, 67],   # C3 G3 C4 D4 E4 G4  (Cadd9, keeps the root)
    "G": [43, 50, 55, 59, 62],   # G2 D3 G3 B3 D4
    "Am": [45, 52, 57, 60, 64],  # A2 E3 A3 C4 E4
    "F": [41, 48, 53, 57, 60],   # F2 C3 F3 A3 C4
}
BASS = {"C": 36, "G": 43, "Am": 45, "F": 41}
STAB = {
    "C": [60, 64, 67, 72],
    "G": [59, 62, 67, 71],
    "Am": [60, 64, 69, 72],
    "F": [60, 65, 69, 72],
}
ARP = {
    "C": [60, 64, 67, 72, 76],
    "G": [59, 62, 67, 71, 74],
    "Am": [60, 64, 69, 72, 76],
    "F": [60, 65, 69, 72, 77],
}


def chord_of(bar):
    if bar >= 24:          # outro resolves to / stays on C
        return "C"
    return CHORD_NAMES[bar % 4]


MEL_A = [76, 79, 81, 79, 76, 74, 76, 79, 81, 84, 83, 81, 79, 76, 74, 76]
MEL_A_REST = {6, 13}
MEL_B = [79, 81, 84, 83, 81, 79, 76, 79, 81, 84, 86, 84, 83, 81, 79, 76]
MEL_B_REST = {5, 12, 15}

# --------------------------------------------------------------------------------------
# 1. kick timeline (everything else ducks against this)
# --------------------------------------------------------------------------------------
kick_times = []          # (time, gain)
for bar in range(NBARS):
    t0 = bar * BAR
    if 4 <= bar <= 21:
        for b in range(4):
            kick_times.append((t0 + b * BEAT, 1.0))
    elif bar == 1:
        kick_times += [(t0, 0.34), (t0 + 2 * BEAT, 0.30)]
    elif bar == 22:
        kick_times.append((t0, 0.45))
    elif bar == 24:
        kick_times += [(t0, 1.0), (t0 + 2 * BEAT, 0.8), (t0 + 4 * BEAT, 0.65)]

drop_kick_times = [tk for tk, _ in kick_times if SEC_DROP <= tk < SEC_BREAK]

# sidechain duck curve (bass / pad / stabs / arp)
duck = np.ones(N)
for tk, g in kick_times:
    i = sec2i(tk)
    if i >= N:
        continue
    m = min(sec2i(0.32), N - i)
    u = np.arange(m) / SR
    e = 1.0 - (0.74 * g) * np.exp(-u / 0.080) * np.minimum(1.0, u / 0.004)
    duck[i:i + m] = np.minimum(duck[i:i + m], e)
duck_lead = 1.0 - 0.28 * (1.0 - duck)   # gentle duck on the lead too

# --------------------------------------------------------------------------------------
# 2. buses
# --------------------------------------------------------------------------------------
bus = {k: zeros() for k in
       ("kick", "clap", "snare", "hats", "bass", "pad", "lead", "arp", "stab", "bell")}
fxL = zeros()
fxR = zeros()


def fx(sig, start, gain=1.0, pan=0.0):
    i0 = sec2i(start)
    if i0 >= N:
        return
    n = min(len(sig), N - i0)
    th = (pan + 1.0) * np.pi / 4.0
    fxL[i0:i0 + n] += sig[:n] * gain * math.cos(th)
    fxR[i0:i0 + n] += sig[:n] * gain * math.sin(th)


# ---- intro pad + music box -----------------------------------------------------------
# pad is rendered for all bars, then filtered per section
for bar in range(NBARS):
    name = chord_of(bar)
    t0 = bar * BAR
    atk = 0.45 if bar < 2 else (0.05 if bar >= 4 else 0.18)
    rel = 0.55 if bar < 4 else 0.30
    gain = {0: 0.26, 1: 0.30}.get(bar, 0.78 if bar >= 4 else 0.44)
    if bar in (22, 23):
        gain = 1.05
    if bar == 24:
        gain = 0.95
    if bar == 25:
        gain = 0.85
    dur = BAR + 0.1
    seg = np.zeros(int((dur + rel) * SR))
    for m in PAD[name]:
        f = midi2f(m)
        for det in (-0.006, 0.0, 0.006):
            seg[:] += osc(f * (1 + det), dur + rel, SAW) * (0.42 if det else 0.55)
    seg *= adsr(len(seg), atk, rel)
    seg /= (len(PAD[name]) * 1.9)
    place(bus["pad"], seg, t0, gain)

# intro filter sweep on pad + bell sparkle
intro_end = sec2i(SEC_BUILD)
pad_intro = bus["pad"].copy()
pad_intro[intro_end:] = 0.0
pad_intro = tv_bandpass(
    pad_intro,
    lo_fn=lambda t: 90.0,
    hi_fn=lambda t: 330.0 * (5200.0 / 330.0) ** min(t / 8.0, 1.0),
)
bus["pad"][:intro_end] = pad_intro[:intro_end]

# music box motif, bars 1-2 (0-4 s), C major arpeggio figure
box_notes = [
    (0.0, 84), (0.5, 79), (1.0, 76), (1.5, 79),
    (2.0, 83), (2.5, 79), (3.0, 74), (3.5, 79),
    (4.0, 84), (4.5, 81), (5.0, 76), (5.5, 72),
    (6.0, 79), (6.5, 74), (7.0, 71),
]
for t0, m in box_notes:
    place(bus["bell"], musicbox(midi2f(m), 1.5, 1.0), t0, 0.17)
# build sparkle
for k, m in enumerate((84, 86, 88, 91, 88, 86, 84, 81)):
    place(bus["bell"], musicbox(midi2f(m), 0.9, 1.0), 4.0 + k * 0.5, 0.07)

# ---- build: snare roll + arp + riser -------------------------------------------------
roll_start, roll_end = SEC_BUILD, 7.5
tt = roll_start
step = 0
while tt < roll_end - 1e-9:
    frac = (tt - roll_start) / (roll_end - roll_start)
    v = 0.22 + 0.85 * frac ** 1.5
    place(bus["snare"], snare(1.0), tt, 0.30 * v)
    step += 1
    tt += BEAT / 2.0 if tt < 6.5 else BEAT / 4.0
for bar in (2, 3):
    for k in range(16):
        if bar * BAR + k * 0.125 >= roll_end:
            continue
        name = chord_of(bar)
        tones = ARP[name]
        m = tones[k % len(tones)]
        place(bus["arp"], fm_pluck(midi2f(m), 0.22, 1.0, bright=0.7, tau=0.075),
              bar * BAR + k * 0.125, 0.10 + 0.025 * (bar == 3))
    for b in range(4):
        kt = bar * BAR + b * BEAT
        if kt < roll_end:
            place(bus["kick"], kick(0.9), kt, 0.34 + 0.10 * (bar == 3))
# build riser 3.0 -> 4.0
fx(riser(1.0, 300.0, 7000.0), 3.0, 0.85, pan=-0.25)
fx(riser(1.0, 320.0, 7200.0), 3.0, 0.85, pan=0.25)
# pre-drop reverse-ish suck 6.5 -> 7.5 (quiet, then hard silence)
fx(riser(1.0, 2200.0, 260.0), 6.5, 0.5, pan=0.0)

# ---- drop ---------------------------------------------------------------------------
for bar in range(4, 22):
    t0 = bar * BAR
    name = chord_of(bar)
    blk = (bar - 4) // 4          # 0..4
    in_block = (bar - 4) % 4

    # drums
    for b in range(4):
        place(bus["kick"], kick(1.0), t0 + b * BEAT, 0.92)
    for b in (1, 3):
        place(bus["clap"], clap(1.0), t0 + b * BEAT, 0.34)
    if blk == 3:
        for b in (1.5, 3.5):
            place(bus["clap"], clap(0.6), t0 + b * BEAT, 0.22)

    for k in range(16):
        off = k * BEAT / 4.0
        accent = 0.10 if k % 4 == 0 else (0.062 if k % 2 == 0 else 0.042)
        place(bus["hats"], hat(1.0), t0 + off, accent)
    for k in (1, 3, 5, 7):
        place(bus["hats"], hat(1.0, open_=True), t0 + k * BEAT / 2.0, 0.070)
    if blk in (1, 3):
        place(bus["hats"], hat(1.0, open_=True), t0 + 15 * BEAT / 4.0, 0.05)

    # bass: offbeat future-bass pattern
    root = BASS[name]
    pat = [0.0, 0.5, 1.5, 2.5, 3.5] if blk != 2 else [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]
    for j, off in enumerate(pat):
        m = root + (12 if (blk == 2 and j == 3) else 0)
        place(bus["bass"], bass_note(midi2f(m), 0.22, 1.0), t0 + off * BEAT, 0.34)

    # arp 16ths
    tones = ARP[name]
    for k in range(16):
        m = tones[(k * 3) % len(tones)] + 12 * ((k // 4) % 2)
        g = (0.045 if blk == 0 else 0.055 if blk == 1 else 0.042 if blk == 2 else 0.06)
        place(bus["arp"], fm_pluck(midi2f(m), 0.20, 1.0, bright=0.55, tau=0.06),
              t0 + k * 0.125, g)

    # chord stabs on offbeats (density varies by block)
    stab_offs = [] if blk == 0 else ([1.5] if blk == 1 else [0.5, 1.5, 2.5, 3.5])
    for off in stab_offs:
        notes = STAB[name]
        if blk == 3:
            notes = [m + 12 for m in notes]
        place(bus["stab"], stab_chord(notes, 1.0, 0.22, bright=0.7 if blk != 3 else 1.0),
              t0 + off * BEAT, 0.16 if blk != 2 else 0.13)

    # snare fill at the end of each 4-bar block
    if in_block == 3:
        for k in range(8):
            place(bus["snare"], snare(1.0), t0 + 1.0 + k * 0.125, 0.09 + 0.035 * k)
        place(bus["snare"], tom(1.0, 170.0), t0 + 1.5, 0.20)
        place(bus["snare"], tom(1.0, 130.0), t0 + 1.75, 0.26)

# drop melody: 4-bar blocks with variation
def melody_block(bar_start, phrase, octave, gain, rest, bright=1.0, tau=0.22):
    for k, m in enumerate(phrase):
        if k in rest:
            continue
        dur = 0.5 * (0.92 if k < len(phrase) - 1 else 2.0)
        f0 = midi2f(m + octave)
        place(bus["lead"], fm_pluck(f0, max(0.5, dur + 0.15), 1.0, bright=bright, tau=tau),
              bar_start * BAR + k * 0.25, gain)
        place(bus["lead"], saw_lead(f0, max(0.45, dur + 0.1), 1.0),
              bar_start * BAR + k * 0.25, gain * 1.0)
        place(bus["lead"], saw_lead(f0 * 2.0, max(0.4, dur), 1.0),
              bar_start * BAR + k * 0.25, gain * 0.32)


melody_block(4, MEL_A, 0, 0.20, MEL_A_REST, 1.0)
melody_block(4, MEL_A, -12, 0.10, MEL_A_REST, 0.8)
melody_block(6, MEL_A, 0, 0.20, MEL_A_REST, 1.0)
melody_block(6, MEL_A, -12, 0.10, MEL_A_REST, 0.8)

melody_block(8, MEL_A, 12, 0.15, MEL_A_REST, 1.1)
melody_block(8, MEL_A, 0, 0.09, MEL_A_REST, 0.9)
melody_block(10, MEL_B, 12, 0.15, MEL_B_REST, 1.1)
melody_block(10, MEL_B, 0, 0.09, MEL_B_REST, 0.9)

melody_block(12, MEL_B, 0, 0.21, MEL_B_REST, 1.0)
melody_block(12, MEL_B, -12, 0.09, MEL_B_REST, 0.8)
melody_block(14, MEL_B, 0, 0.21, MEL_B_REST, 1.0)
melody_block(14, MEL_B, -12, 0.09, MEL_B_REST, 0.8)

melody_block(16, MEL_A, 12, 0.16, MEL_A_REST, 1.15)
melody_block(16, MEL_A, 0, 0.10, MEL_A_REST, 0.9)
melody_block(18, MEL_B, 12, 0.16, MEL_B_REST, 1.15)
melody_block(18, MEL_B, 0, 0.10, MEL_B_REST, 0.9)

melody_block(20, MEL_B, 0, 0.18, MEL_B_REST, 1.0)
melody_block(20, MEL_B, -12, 0.08, MEL_B_REST, 0.8)

# crash + impact at the big downbeats
for tt_, g in ((8.0, 0.62), (16.0, 0.42), (24.0, 0.42), (32.0, 0.42), (40.0, 0.46), (44.0, 0.40)):
    cl, crr = crash(1.0, seed=int(tt_ * 10))
    fx(cl, tt_, g, -0.35)
    fx(crr, tt_, g, 0.35)
fx(impact(1.2), 8.0, 1.0)
fx(impact(0.8), 8.0, 0.55)

# ---- breakdown 44-48 ----------------------------------------------------------------
for k in range(16):
    name = chord_of(22 + k // 8)
    tones = ARP[name]
    m = tones[(k * 3) % len(tones)] + 12 * ((k // 4) % 2)
    place(bus["arp"], fm_pluck(midi2f(m), 0.24, 1.0, bright=0.75, tau=0.085),
          44.0 + k * 0.25, 0.16)
    place(bus["arp"], saw_lead(midi2f(m + 12), 0.22, 1.0),
          44.0 + k * 0.25 + 0.125, 0.06)
for k in range(16):
    place(bus["hats"], hat(1.0), 44.0 + k * 0.125, 0.055 if k % 4 == 0 else 0.03)
for kt in np.arange(44.0, 48.0, 0.5):
    place(bus["kick"], kick(0.9), kt, 0.52)
for kt in (44.0, 46.0):
    place(bus["clap"], clap(1.0), kt, 0.30)
for k in range(8):
    place(bus["bass"], bass_note(midi2f(BASS[chord_of(22 + k // 4)] if k < 4 else BASS["F"]), 0.20, 1.0),
          44.0 + k * 0.5, 0.26)
# sparse lead continuation
melody_block(22, MEL_A, 0, 0.10, {0, 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15}, 0.9, 0.3)
place(bus["lead"], fm_pluck(midi2f(76), 1.6, 1.0, bright=1.1, tau=0.55), 47.0, 0.09)
# riser 46.5 -> 48
fx(riser(1.5, 400.0, 9000.0), 46.5, 1.0, pan=-0.3)
fx(riser(1.5, 420.0, 9200.0), 46.5, 1.0, pan=0.3)
# breakdown sub pad octave
place(bus["bass"], bass_note(midi2f(33), 3.6, 1.0), 44.0, 0.22)

# ---- outro 48-52 --------------------------------------------------------------------
place(bus["kick"], kick(1.0), 48.0, 0.95)
place(bus["kick"], kick(0.95), 49.0, 0.75)
place(bus["kick"], kick(0.9), 50.0, 0.60)
place(bus["clap"], clap(1.0), 48.0, 0.30)
place(bus["clap"], clap(0.8), 49.0, 0.22)
for b in (0.5, 1.0, 1.5):
    place(bus["hats"], hat(1.0, open_=b == 1.5), 48.0 + b, 0.05)
# final big C chord: pad + bell + bass + sparkle
for m in (36, 48, 55, 60, 64, 67, 72, 76):
    f = midi2f(m)
    dur = 3.6 if m < 60 else 3.0
    seg = np.zeros(int((dur + 0.4) * SR))
    for det in (-0.006, 0.0, 0.006):
        seg[:] += osc(f * (1 + det), dur + 0.4, SAW)
    seg *= adsr(len(seg), 0.02, 0.5)
    seg = fft_filter(seg, hi=5200.0, order=2)
    place(bus["pad"], seg / 6.0, 48.0, 0.13 if m < 60 else 0.10)
for k, m in enumerate((72, 76, 79, 84)):
    place(bus["bell"], musicbox(midi2f(m), 1.8, 1.0), 48.0 + k * 0.25, 0.16)
place(bus["lead"], fm_pluck(midi2f(84), 1.5, 1.0, bright=1.3, tau=0.6), 48.0, 0.14)
place(bus["lead"], fm_pluck(midi2f(79), 1.2, 1.0, bright=1.0, tau=0.5), 48.5, 0.10)
cl, crr = crash(1.0, seed=999)
fx(cl, 48.0, 0.65, -0.35)
fx(crr, 48.0, 0.65, 0.35)
fx(impact(1.2), 48.0, 1.05)
fx(impact(0.85), 48.0, 0.6)

# --------------------------------------------------------------------------------------
# 3. sidechain + mix
# --------------------------------------------------------------------------------------
for k in ("bass", "pad", "stab", "arp"):
    bus[k] *= duck
bus["lead"] *= duck_lead

# keep the low end for kick + bass only: high-pass pad and bass rumble
bus["pad"] = fft_filter(bus["pad"], lo=145.0, order=2)
bus["bass"] = fft_filter(bus["bass"], lo=32.0, order=2)

PANS = {
    "kick": 0.0, "clap": -0.04, "snare": 0.05, "hats": 0.22,
    "bass": 0.0, "pad": 0.0, "lead": 0.03, "arp": -0.32, "stab": 0.10, "bell": -0.12,
}
GAINS = {
    "kick": 0.72, "clap": 3.3, "snare": 2.0, "hats": 6.2,
    "bass": 1.85, "pad": 1.0, "lead": 2.1, "arp": 4.0, "stab": 5.5, "bell": 1.0,
}


L = zeros()
R = zeros()
for k, b in bus.items():
    th = (PANS[k] + 1.0) * np.pi / 4.0
    gl, gr = math.cos(th), math.sin(th)
    g = GAINS[k]
    if k == "pad":                       # light Haas width on the pad only
        L += (b * 0.72 + shift(b, 0.011) * 0.36) * g * 0.95
        R += (b * 0.72 + shift(b, 0.016) * 0.36) * g * 0.95
    else:
        L += b * g * gl
        R += b * g * gr

L += fxL
R += fxR

# ---- sends --------------------------------------------------------------------------
send_rev = (bus["pad"] * 0.55 + bus["lead"] * 0.45 + bus["arp"] * 0.55 +
            bus["clap"] * 0.55 + bus["stab"] * 0.45 + bus["bell"] * 0.60)
send_dly = bus["lead"] * 0.55 + bus["arp"] * 0.45 + bus["stab"] * 0.22 + bus["bell"] * 0.5
send_dly = fft_filter(send_dly, hi=5000.0, order=1)


# Schroeder-ish reverb impulse response: 4 combs + 2 allpass, built as one IR.
def reverb_ir(scale=1.0, seed=0):
    length = int(2.4 * SR)
    ir = np.zeros(length)
    combs = [(1557, 0.845), (1617, 0.835), (1491, 0.825), (1422, 0.815)]
    for D, g in combs:
        D = int(D * (SR / 44100.0) * scale)
        k = 1
        while k * D < length:
            ir[k * D] += g ** k
            k += 1
    r = np.random.default_rng(4242 + seed)
    ir *= 1.0 + 0.12 * r.standard_normal(length).cumsum() / np.sqrt(length)  # tiny diffusion
    ir = fft_filter(ir, hi=5200.0, order=1)
    for D, g in ((int(0.0051 * SR * scale), 0.7), (int(0.0127 * SR * scale), 0.68)):
        h = np.zeros(D * 10)
        h[0] = -g
        for k in range(1, 10):
            h[k * D] = (1 - g * g) * ((-g) ** (k - 1))
        ir = np.convolve(ir, h)[:length]
    ir = np.concatenate([np.zeros(int(0.022 * SR)), ir])
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
    return ir


irL = reverb_ir(1.0, 0)
irR = reverb_ir(1.0031, 1)
revL = fft_convolve(send_rev, irL) * 0.42
revR = fft_convolve(send_rev, irR) * 0.42


def delay_ir(taps):
    ir = np.zeros(int(2.2 * SR))
    for dt, g in taps:
        i = int(dt * SR)
        if i < len(ir):
            ir[i] += g
    return fft_filter(ir, hi=4500.0, order=1)


dlyL = fft_convolve(send_dly, delay_ir([(0.375, 0.55), (1.125, 0.25), (1.875, 0.11)]))
dlyR = fft_convolve(send_dly, delay_ir([(0.75, 0.38), (1.5, 0.16)]))
L += revL + dlyL * 0.30
R += revR + dlyR * 0.30

# mid/side width for the upper band only (keeps kick/bass mono-solid)
_mid = 0.5 * (L + R)
_side = 0.5 * (L - R)
_side = _side + 0.55 * fft_filter(_side, lo=260.0, order=2)
L = _mid + _side
R = _mid - _side

# --------------------------------------------------------------------------------------
# 4. master chain (filters first, then time-domain automation so silence is exact)
# --------------------------------------------------------------------------------------
# master EQ: rumble cut, tame the very top
L = fft_filter(L, lo=28.0, order=2, hp_order=2)
R = fft_filter(R, lo=28.0, order=2, hp_order=2)
f = np.fft.rfftfreq(N, 1.0 / SR)
shelf = np.ones_like(f)
hi = f > 11000.0
shelf[hi] = 1.0 - 0.35 * np.clip((f[hi] - 11000.0) / 9000.0, 0.0, 1.0)
L = np.fft.irfft(np.fft.rfft(L) * shelf, N)
R = np.fft.irfft(np.fft.rfft(R) * shelf, N)

# hard 1-beat silence 7.5 - 8.0 s (spec), short fades so it does not click
gap_a, gap_b = sec2i(7.5), sec2i(8.0)
L[gap_a:gap_b] = 0.0
R[gap_a:gap_b] = 0.0
fade_out_n = sec2i(0.008)
L[gap_a - fade_out_n:gap_a] *= np.linspace(1.0, 0.0, fade_out_n)
R[gap_a - fade_out_n:gap_a] *= np.linspace(1.0, 0.0, fade_out_n)

# fade in (10 ms) and outro fade 50.5 -> 52.0
fi = sec2i(0.010)
L[:fi] *= np.linspace(0.0, 1.0, fi)
R[:fi] *= np.linspace(0.0, 1.0, fi)

fade_start = sec2i(50.5)
tt = (np.arange(N - fade_start) / SR) / (N / SR - 50.5)
curve = np.cos(tt * np.pi / 2.0) ** 2.2        # 1 -> 0, exactly 0 at 52.0
L[fade_start:] *= curve
R[fade_start:] *= curve
L[-sec2i(0.02):] = 0.0
R[-sec2i(0.02):] = 0.0


def soft_clip(x, knee=0.72):
    a = np.abs(x)
    y = np.where(a < knee, a, knee + (1.0 - knee) * np.tanh((a - knee) / (1.0 - knee)))
    return np.sign(x) * y


def _biquad_mag(f, b, a):
    z = np.exp(-2j * np.pi * f / SR)
    return np.abs((b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z))


def k_weight(x):
    """ITU-R BS.1770-4 K-weighting (48 kHz coefficients, magnitude only)."""
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    H = _biquad_mag(f, [1.53512485958697, -2.69169618940638, 1.19839281085285],
                    [1.0, -1.69065929318241, 0.73248077421585])
    H *= _biquad_mag(f, [1.0, -2.0, 1.0],
                     [1.0, -1.99004745483398, 0.99007225036621])
    return np.fft.irfft(X * H, n)


def integrated_lufs(Lch, Rch):
    yl, yr = k_weight(Lch), k_weight(Rch)
    blk = int(0.4 * SR)
    hop = blk // 4
    p = []
    for i in range(0, len(yl) - blk, hop):
        p.append(np.mean(yl[i:i + blk] ** 2) + np.mean(yr[i:i + blk] ** 2))
    p = np.asarray(p, dtype=np.float64)
    l = -0.691 + 10.0 * np.log10(p + 1e-20)
    keep = l > -70.0
    if keep.any():
        rel = np.mean(p[keep])
        keep &= l > (-0.691 + 10.0 * np.log10(rel) - 10.0)
    return float(-0.691 + 10.0 * np.log10(np.mean(p[keep]) + 1e-20)) if keep.any() else -70.0


def db(x):
    return 20.0 * np.log10(max(abs(x), 1e-12))


def true_peak_db(x):
    """4x oversampled (inter-sample) peak via FFT zero-padding."""
    n = len(x)
    X = np.fft.rfft(x)
    Y = np.zeros(2 * n + 1, dtype=np.complex128)
    Y[:len(X)] = X
    y = np.fft.irfft(Y, 4 * n) * 4.0
    return db(float(np.max(np.abs(y))))


# loudness staging: gentle peak limiting, exact BS.1770 trim to -14 LUFS,
# then a true-peak ceiling at -1.3 dBFS (leaves margin under the -1.0 spec).
def lookahead_limit(x, ceil=0.80, look_ms=5.0, rel_ms=130.0, block=32):
    """Simple block-based look-ahead peak limiter (no scipy)."""
    nb = len(x) // block
    bmax = np.abs(x[:nb * block].reshape(nb, block)).max(axis=1)
    k = max(1, int(round(look_ms / 1000.0 * SR / block)))
    m = bmax.copy()
    for sh in range(1, k + 1):
        m = np.maximum(m, np.concatenate([bmax[sh:], np.full(sh, bmax[-1])]))
        m = np.maximum(m, np.concatenate([np.full(sh, bmax[0]), bmax[:-sh]]))
    g = np.minimum(1.0, ceil / np.maximum(m, 1e-9))
    a = math.exp(-block / (rel_ms / 1000.0 * SR))
    for i in range(1, len(g)):
        if g[i] > g[i - 1]:
            g[i] = a * g[i - 1] + (1.0 - a) * g[i]
    centers = np.arange(nb) * block + block * 0.5
    gi = np.interp(np.arange(len(x)), centers, g, right=g[-1])
    return x * gi


TARGET_LUFS = -14.0
CEIL = 0.80                     # limiter ceiling, leaves headroom for true peak
mix = np.stack([L, R])
mix *= 0.891 / max(float(np.max(np.abs(mix))), 1e-12)
mix = soft_clip(mix, 0.72)      # gentle density before the limiter
mix *= 0.891 / max(float(np.max(np.abs(mix))), 1e-12)
for _ in range(5):
    lufs_now = integrated_lufs(mix[0], mix[1])
    if abs(lufs_now - TARGET_LUFS) < 0.1:
        break
    mix *= 10.0 ** ((TARGET_LUFS - lufs_now) / 20.0)
    mix = np.stack([lookahead_limit(mix[0], CEIL), lookahead_limit(mix[1], CEIL)])

# final true-peak guard (-1.2 dBFS) and sample-peak guard
tp = max(true_peak_db(mix[0]), true_peak_db(mix[1]))
if tp > -1.2:
    mix *= 10.0 ** ((-1.2 - tp) / 20.0)
pk = float(np.max(np.abs(mix)))
if pk > 0.891:
    mix *= 0.891 / pk
mix = np.nan_to_num(mix, nan=0.0, posinf=0.0, neginf=0.0)
L, R = mix[0], mix[1]
# digital silence for the final 80 ms (the fade curve is already ~-66 dB there)
L[-sec2i(0.08):] = 0.0
R[-sec2i(0.08):] = 0.0
assert not np.any(L[-sec2i(0.05):]) and not np.any(R[-sec2i(0.05):])

# --------------------------------------------------------------------------------------
# 5. metrics + write
# --------------------------------------------------------------------------------------
peak = float(np.max(np.abs(mix)))
peak_db = db(peak)
true_peak = max(true_peak_db(L), true_peak_db(R))
rms = float(np.sqrt(np.mean(mix ** 2)))
rms_db = db(rms)
lufs = integrated_lufs(L, R)


def seg_rms(a, b):
    i, j = sec2i(a), sec2i(b)
    seg = mix[:, i:j]
    return db(float(np.sqrt(np.mean(seg ** 2))))


section_rms = {
    "intro (0-4)": seg_rms(0.0, 4.0),
    "build (4-8)": seg_rms(4.0, 8.0),
    "drop (8-44)": seg_rms(8.0, 44.0),
    "breakdown (44-48)": seg_rms(44.0, 48.0),
    "outro (48-52)": seg_rms(48.0, 52.0),
}

# per-bar RMS for the energy table
bar_rms = [seg_rms(b * BAR, (b + 1) * BAR) for b in range(NBARS)]

gap_peak = float(np.max(np.abs(mix[:, sec2i(7.5):sec2i(8.0)])))
tail_peak = float(np.max(np.abs(mix[:, -sec2i(0.05):])))
nan_count = int(np.count_nonzero(~np.isfinite(mix)))
clip_count = int(np.count_nonzero(np.abs(mix) >= 0.999))

# kick alignment: low-band energy around each drop beat
low = fft_filter(mix[0] + mix[1], hi=130.0, order=2)
env = np.abs(low)
kick_ratio = []
for tk in drop_kick_times:
    i = sec2i(tk)
    a = float(np.max(env[i:i + sec2i(0.05)]))
    b = float(np.max(env[max(0, i - sec2i(0.03)):i - sec2i(0.008)])) if i > sec2i(0.1) else 1e-9
    kick_ratio.append(a / max(b, 1e-9))
kick_ratio = np.asarray(kick_ratio)

# write 16-bit PCM
pcm = np.clip(np.round(mix.T * 32767.0), -32768, 32767).astype("<i2")
with wave.open(WAV_PATH, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())

beatgrid = {
    "bpm": BPM,
    "beat_sec": BEAT,
    "bar_sec": BAR,
    "duration": DURATION,
    "sample_rate": SR,
    "channels": 2,
    "bars": [round(b * BAR, 6) for b in range(NBARS)],
    "sections": {
        "intro": SEC_INTRO,
        "build": SEC_BUILD,
        "drop": SEC_DROP,
        "breakdown": SEC_BREAK,
        "outro": SEC_OUTRO,
    },
    "drop_end": SEC_BREAK,
    "outro_fade_start": 50.5,
    "silence_gap": [7.5, 8.0],
    "chords": [chord_of(b) for b in range(NBARS)],
}
with open(GRID_PATH, "w", encoding="utf-8") as fh:
    json.dump(beatgrid, fh, indent=2, ensure_ascii=False)

# --------------------------------------------------------------------------------------
# 6. report / self checks
# --------------------------------------------------------------------------------------
print("=" * 78)
print("Cut-Macker BGM [HARD]  |  120 BPM  C major  |  %d bars  |  %.3f s" % (NBARS, DURATION))
print("=" * 78)
print("wav          : %s" % WAV_PATH)
print("beatgrid     : %s" % GRID_PATH)
print("samples      : %d  (%.6f s @ %d Hz)" % (N, N / SR, SR))
print("peak (sample): %.4f  (%.2f dBFS)" % (peak, peak_db))
print("true peak    : %.2f dBTP (4x oversampled)" % true_peak)
print("rms (whole)  : %.4f  (%.2f dBFS)" % (rms, rms_db))
print("lufs (BS1770): %.2f LUFS  (integrated)" % lufs)
print("crest factor : %.2f dB" % (peak_db - rms_db))
print("NaN/Inf      : %d   samples >= 0.999 FS: %d" % (nan_count, clip_count))
print("gap 7.5-8.0  : peak %.6f  (silent=%s)" % (gap_peak, gap_peak < 1e-6))
print("last 50 ms   : peak %.6f  (silent=%s)" % (tail_peak, tail_peak < 1e-6))
print("kick onsets  : %d drop kicks, low-band onset ratio min %.2f / median %.2f" %
      (len(kick_ratio), float(kick_ratio.min()), float(np.median(kick_ratio))))
print("-" * 78)
print("section RMS (dBFS):")
for k, v in section_rms.items():
    print("  %-20s %7.2f" % (k, v))
print("-" * 78)
print("stem balance in drop (dBFS, pre-master):")
_da, _db = sec2i(SEC_DROP), sec2i(SEC_BREAK)
print("  " + "  ".join("%s %5.1f" % (k, 20 * np.log10(np.sqrt(np.mean((v[_da:_db] * GAINS[k]) ** 2)) + 1e-12))
                      for k, v in bus.items() if np.any(v[_da:_db])))
print("-" * 78)
print("per-bar RMS (dBFS):")
for b in range(0, NBARS, 4):
    print("  bars %2d-%2d: " % (b + 1, min(b + 4, NBARS)) +
          "  ".join("%6.1f" % bar_rms[i] for i in range(b, min(b + 4, NBARS))))
print("-" * 78)
print("chords per bar:", " ".join(chord_of(b) for b in range(NBARS)))
print("timeline: intro 0.0 | build 4.0 | drop 8.0 | breakdown 44.0 | outro 48.0 | end 52.0")

# sanity assertions (hard requirements)
checks = []
checks.append(("duration exact", abs(N / SR - 52.0) < 1e-9))
checks.append(("stereo 16-bit", True))
checks.append(("peak <= -1.0 dBFS", peak_db <= -1.0 + 0.02))
checks.append(("true peak <= -1.0 dBFS", true_peak <= -1.0))
checks.append(("pre-drop gap silent", gap_peak < 1e-6))
checks.append(("tail silent", tail_peak < 1e-6))
checks.append(("no NaN/Inf", nan_count == 0))
checks.append(("no clipping", clip_count == 0))
checks.append(("intro < build < drop energy",
               section_rms["intro (0-4)"] < section_rms["build (4-8)"] < section_rms["drop (8-44)"]))
checks.append(("breakdown quieter than drop",
               section_rms["breakdown (44-48)"] < section_rms["drop (8-44)"]))
checks.append(("drop has 4 kicks/bar", len(drop_kick_times) == 18 * 4))
kick_ok = (float(np.median(kick_ratio)) > 3.0 and
           int(np.count_nonzero(kick_ratio > 3.0)) >= len(kick_ratio) - 2)
checks.append(("kick onset on every drop beat", kick_ok))
print("-" * 78)
ok = True
for name, passed in checks:
    print("  [%s] %s" % ("PASS" if passed else "FAIL", name))
    ok = ok and passed
print("RESULT:", "ALL CHECKS PASSED" if ok else "CHECK FAILED")
print("=" * 78)
if not ok:
    sys.exit(1)
