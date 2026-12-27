"""Original score and effects for "Fix the leak first", synthesised from scratch.

128.6 beats per minute in D. The opening is thin and keeps slipping; each
patched leak adds one layer (bass, then drums, then chords), so the tune only
holds together once the bucket does. Times are absolute seconds.

    python score.py <out-dir>      -> music.wav, effects.wav, mix.wav
"""
import importlib.util, os, sys
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("voices", os.path.join(HERE, "..", "..", "film", "score.py"))
v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
BEAT, END_BEAT = 28 / 60, 53
DURATION = END_BEAT * BEAT
v.DURATION = DURATION; v.N = int(v.SR * DURATION)

D, Bm, G, A, Em = [38, 57, 62, 66], [47, 59, 62, 66], [43, 59, 62, 67], [45, 57, 61, 64], [40, 59, 64, 67]
CHORDS = [(0, Bm), (4, G), (9, Em), (12, A), (14, Bm), (18, G), (22, A), (26, Em), (28, A), (30, D), (32, G), (34, D), (36, G), (37, A),
          (40, Bm), (42, G), (44, A), (46, D)]
PATCH = [18 * BEAT + .5, 22 * BEAT + .5, 26 * BEAT + .5]
RIFF = [3, 2, 1, 2, 3, 1, 2, 1]


def chord_at(beat):
    return [ch for b, ch in CHORDS if beat >= b - 1e-6][-1]


def music():
    m = v.Bus()
    for i, (b, ch) in enumerate(CHORDS):
        b1 = CHORDS[i + 1][0] if i + 1 < len(CHORDS) else END_BEAT - 1.5
        g = .05 if b < 26 else .1
        m.add(max(0, b * BEAT - .05), v.pad([n + (12 if b >= 30 else 0) for n in ch[1:]], (b1 - b) * BEAT + .4), g)
    for h in range(0, 92):
        b = h / 2; t = b * BEAT; ch = chord_at(b); full = 30 <= b < 39
        if 39 <= b < 40:
            continue
        busy = 5 <= b < 14
        if h % 2 == 0 or busy or b >= 18:                       # the riff, thin at first
            m.add(t, v.pluck(ch[RIFF[h % 8]] + 12, .5, .8), .13 if b < 18 else .15, pan=.3 if h % 2 else -.3)
        if (18 <= b < 39 or b >= 40) and h % 2 == 0:            # layer one: bass
            m.add(t, v.bass(ch[0] if ch[0] < 46 else ch[0] - 12, .38), .34)
        if 22 <= b < 39 or b >= 40:                             # layer two: drums
            if h % 2 == 0: m.add(t, v.kick(), .46 if full else .34)
            if h % 4 == 2: m.add(t, v.snap(), .19 if full else .13, pan=-.1)
            m.add(t + BEAT / 4, v.shaker(.7), .06, pan=.35)
        if full and h % 2 == 1:                                 # everything, offbeat chords
            for n in ch[1:]: m.add(t, v.pluck(n + 12, .3, .6), .07)
        if full and h % 4 == 0:
            m.add(t, v.bell(ch[3] + 12, 1.0), .05, pan=.2)
    z = 46 * BEAT + .3
    for k, n in enumerate([50, 57, 62, 66, 69, 74]):
        m.add(z + k * .02, v.bell(n + 12, 2.6), .12, pan=(k - 2.5) / 5)
    m.add(z, v.bass(38, .9), .42); m.add(z, v.kick(), .5)
    return m.b


def effects():
    s = v.Bus(); r = np.random.default_rng(5)
    t = 0.05
    while t < 39 * BEAT:                                        # drops landing, denser when the tap is open
        op = 1 if 4.6 * BEAT < t < 14.5 * BEAT or t > 30.6 * BEAT else 0
        s.add(t, v.pluck(86 + int(r.integers(0, 9)), .12, .3), (.045 if op else .08) * r.uniform(.6, 1), pan=r.uniform(-.2, .2))
        t += (.055 if op else .19) * r.uniform(.7, 1.3)
    t = 0.1
    while t < PATCH[2]:                                         # and what lands on the floor
        n = sum(t < x for x in PATCH); op = 4.6 * BEAT < t < 14.5 * BEAT
        s.add(t, v.tick(700 + r.uniform(0, 500), .02), (.09 if op else .07) * n / 3, pan=r.choice([-.7, .7]))
        t += (.06 if op else .2) * r.uniform(.6, 1.4)
    for b in (4, 30):                                           # the tap is turned
        for k in range(6): s.add(b * BEAT + k * .075, v.tick(1500 + 120 * k, .01), .16, pan=-.25)
        s.add(b * BEAT + .1, v.swish(.7, 500, 2600), .15)
    for k in range(3):
        s.add(9 * BEAT + k * .18, v.pluck(62 - 2 * k, .4, .4), .17, pan=[-.4, .4, -.4][k])
    s.add(14 * BEAT, v.swish(.45, 2600, 500), .12)
    for k, (P, b) in enumerate(zip(PATCH, (17.95, 21.8, 25.8))):
        pan = [-.35, .35, -.35][k]
        s.add(b * BEAT, v.swish(.35, 700, 2400), .11, pan=pan)
        s.add(P + .06, v.thud(95), .4, pan=pan); s.add(P + .06, v.snap(), .2, pan=pan)
        s.add(P + .16, v.bell(74 + [0, 4, 7][k], 1.0), .12, pan=pan)
    s.add(29.6 * BEAT, v.swish(.45, 2400, 700), .13)
    s.add(38.2 * BEAT, v.swish(.8, 400, 4200), .22); s.add(40 * BEAT, v.thud(60), .4)       # into the bucket
    s.add(40.5 * BEAT, v.thud(120), .22); s.add(42.5 * BEAT, v.thud(150), .22); s.add(42.5 * BEAT, v.bell(78, .9), .08)
    s.add(46 * BEAT - .02, v.swish(.45, 600, 3800), .24)
    return s.b


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    mu, sf = music(), effects()
    g = .89 / np.abs(mu + sf).max()
    for name, x in [("music", mu * g), ("effects", sf * g), ("mix", v.master(mu + sf))]:
        wavfile.write(os.path.join(out, name + ".wav"), v.SR, (x * 32767).astype(np.int16))
