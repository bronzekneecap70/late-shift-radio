"""Make a short station-ID music sting: a guitar-like strum (Karplus-Strong) + bell chimes."""
import sys, numpy as np, soundfile as sf

SR = 44100

def pluck(freq, dur, bright=0.5, seed=0):
    rng = np.random.default_rng(seed)
    n = int(SR * dur)
    p = int(SR / freq)
    buf = rng.uniform(-1, 1, p)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        nxt = buf[(i + 1) % p]
        buf[i % p] = 0.996 * ((1 - bright) * buf[i % p] + bright * nxt) if True else 0
        buf[i % p] = 0.996 * 0.5 * (out[i] + nxt)
    return out

def bell(freq, dur, amp=0.3):
    t = np.arange(int(SR * dur)) / SR
    env = np.exp(-t * 2.2)
    mod = 1.4 * np.exp(-t * 3.0) * np.sin(2 * np.pi * freq * 3.5 * t)
    return amp * env * np.sin(2 * np.pi * freq * t + mod)

def place(track, sig, start):
    s = int(SR * start)
    e = min(len(track), s + len(sig))
    track[s:e] += sig[: e - s]

def note(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)

total = 4.2
mix = np.zeros(int(SR * total))

# Open G major strum (G2 B2 D3 G3 B3 G4), down-strum with small delays
chord = [43, 47, 50, 55, 59, 67]
for i, m in enumerate(chord):
    place(mix, 0.32 * pluck(note(m), 3.8, seed=i), 0.02 + i * 0.022)

# Rising chime arpeggio G5 B5 D6, then G6 ring
for i, m in enumerate([79, 83, 86, 91]):
    place(mix, bell(note(m), 2.8, 0.22 if i < 3 else 0.28), 0.10 + i * 0.16)

# Final low bell under the voice
place(mix, bell(note(55), 3.0, 0.18), 0.75)

# Fade tail
fade = int(SR * 0.8)
mix[-fade:] *= np.linspace(1, 0, fade)
mix /= np.max(np.abs(mix)) * 1.12
stereo = np.stack([mix, np.roll(mix, 220) * 0.96], axis=1)  # small width
sf.write(sys.argv[1], stereo, SR)
