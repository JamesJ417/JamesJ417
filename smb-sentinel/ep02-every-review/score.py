"""Original score and effects for "Answer every review", synthesised from scratch.

Faster than episode one (120 beats per minute), in G, with a clave figure.
Times are absolute seconds on the picture's timeline (see film.html).

    python score.py <out-dir>      -> music.wav, effects.wav, mix.wav
"""
import importlib.util, os, sys
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("voices", os.path.join(HERE, "..", "..", "film", "score.py"))
v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
DURATION = 24.0
v.DURATION = DURATION; v.N = int(v.SR * DURATION)
BEAT, END_BEAT = 0.5, 48

G, D, Em, C, Am = [43, 55, 59, 62], [38, 57, 62, 66], [40, 55, 59, 64], [36, 55, 60, 64], [45, 57, 60, 64]
CHORDS = [(0, Em), (2, C), (4, D), (6, G), (8, D), (10, Em), (12, C), (14, G), (16, D), (18, C), (19, Em), (21, C), (23, D),
          (24, Am), (26, Em), (28, D), (29, G), (31, D), (33, Em), (35, C), (37, C), (39, D), (42, G)]


def chord_at(beat):
    c = CHORDS[0][1]
    for b, ch in CHORDS:
        if beat >= b - 1e-6:
            c = ch
    return c


def rim():
    n = int(v.SR * .05); t = np.arange(n) / v.SR
    return (np.sin(2 * np.pi * 1750 * t) + .6 * np.sin(2 * np.pi * 2630 * t)) * np.exp(-t / .007)


def music():
    m = v.Bus()
    for i, (b, ch) in enumerate(CHORDS):
        b1 = CHORDS[i + 1][0] if i + 1 < len(CHORDS) else END_BEAT
        m.add(b * BEAT - .05, v.pad([n + 12 for n in ch[1:]], (b1 - b) * BEAT + .4), .085 if b < 14 or b >= 37 else .06)
    pattern = [1, 3, 2, 3, 1, 2, 3, 2]
    for e in range(12, 84):                                   # mallets from "show AI how you talk"
        beat = e / 2; ch = chord_at(beat)
        if 12 <= e < 28 and e % 2:
            continue
        m.add(beat * BEAT, v.pluck(ch[pattern[e % 8]] + 12 + (12 if e % 8 == 3 else 0), .7), .16, pan=(-.35 if e % 2 else .3))
    clave = [0, 3, 6, 10, 12]                                 # son clave over two bars of eighths
    for b in range(0, 42):
        t = b * BEAT; ch = chord_at(b)
        for k in range(2):
            e = (b * 2 + k) % 16
            if e in clave and b >= 6:
                m.add(t + k * BEAT / 2, rim(), .16, pan=.35)
            if b >= 14:
                m.add(t + k * BEAT / 2, v.shaker(1 if k else .5), .085, pan=-.3)
        if b >= 14 and b < 37:
            m.add(t, v.bass(ch[0] if ch[0] >= 40 else ch[0] + 12, .42), .3)
            m.add(t + BEAT * .75, v.bass(ch[0] if ch[0] >= 40 else ch[0] + 12, .2), .16)
            if b % 2 == 0:
                m.add(t, v.kick(), .48)
            else:
                m.add(t, v.snap(), .2, pan=.1)
        elif b < 14:
            if b % 2 == 0:
                m.add(t, v.bass(ch[0] if ch[0] >= 40 else ch[0] + 12, .6), .26)
    for t, g in [(3.0, .5), (7.0, .55), (14.5, .5), (18.5, .45)]:
        m.add(t, v.kick(), g)
    for k, note in enumerate([55, 62, 67, 71, 74, 79]):       # the signature chord
        m.add(21.3 + k * .018, v.bell(note + 12, 2.4), .12, pan=(k - 2.5) / 5)
    m.add(21.3, v.bass(43, .9), .4); m.add(21.3, v.kick(), .5)
    return m.b


def effects():
    s = v.Bus()
    for k in range(7):                                        # reviews arrive from both sides
        t0 = -0.5 + k * 0.36; side = .6 if k % 2 else -.6
        if t0 > 0:
            s.add(t0, v.swish(.36, 2400, 800), .12, pan=side)
        if t0 + .36 > 0:
            s.add(t0 + .36, v.thud(115 - 5 * k), .2, pan=side * .5); s.add(t0 + .42, v.tick(1300, .01), .1, pan=.4)
    n = int(v.SR * .3)
    crunch = np.repeat(v.noise(.3)[::40], 40)[:n] * np.sin(np.pi * np.linspace(0, 1, n))
    s.add(2.98, v.band(crunch, 500, 5000), .13)
    for k, tm in enumerate([4.05, 4.75, 5.45]):               # three habits are picked out and kept
        s.add(tm, v.tick(1700 + 200 * k, .015), .18, pan=-.2)
        s.add(tm + .18, v.pluck(74 + 3 * k + (1 if k == 2 else 0), .5), .18, pan=.1)
    for k, note in enumerate([79, 83, 86]):
        s.add(6.16 + k * .026, v.bell(note, 1.1), .1, pan=.35)
    for r, words in enumerate([10, 15, 17]):                  # three drafts
        T = 7.0 + 2.5 * r
        s.add(T - .04, v.swish(.36, 900, 3000), .16, pan=.3)
        for i in range(words):
            s.add(T + .42 + i * .07, v.tick(2500 + 250 * (i % 3), .004), .08, pan=-.1)
        s.add(T + 2.08, v.pluck(79 + 2 * r, .4), .18, pan=-.5 + .5 * r); s.add(T + 2.1, v.thud(140), .1)
    s.add(14.48, v.swish(.4, 700, 2800), .2)
    for k in range(3):
        s.add(14.58 + k * .1 + .3, v.thud(105 - 8 * k), .22)
    for k, tm in enumerate([15.4, 16.9, 17.45]):              # approved, one by one
        s.add(tm, v.tick(2400, .006), .22); s.add(tm + .02, v.bell(81 + 2 * k, .9), .1, pan=.4)
    s.add(15.85, v.tick(1500, .02), .2)                       # a promise the owner did not make
    s.add(16.3, v.swish(.24, 3000, 1200), .2)
    s.add(18.48, v.swish(.45, 500, 3600), .26)                # the seam opens on the wall
    for k in range(7):
        s.add(18.95 + k * .085, v.pluck(76 + 2 * k, .2, .5), .12, pan=.4)
    s.add(19.56, v.bell(88, 1.2), .1); s.add(19.56, v.bell(83, 1.2), .08)
    s.add(20.98, v.band(crunch, 500, 5000), .13)
    return s.b


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    mu, sf = music(), effects()
    g = .89 / np.abs(mu + sf).max()
    for name, x in [("music", mu * g), ("effects", sf * g), ("mix", v.master(mu + sf))]:
        wavfile.write(os.path.join(out, name + ".wav"), v.SR, (x * 32767).astype(np.int16))
