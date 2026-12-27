"""Original score and effects for "Start with one job", synthesised from scratch.

Reuses the voices from film/score.py with a different key, pattern and palette.
Times are absolute seconds on the picture's timeline (see film.html).

    python score.py <out-dir>      -> music.wav, effects.wav, mix.wav
"""
import importlib.util, os, sys
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("voices", os.path.join(HERE, "..", "..", "film", "score.py"))
v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
DURATION = 21.6
v.DURATION = DURATION; v.N = int(v.SR * DURATION)
BEAT, END_BEAT = 0.6, 36

F, C, Dm, Bb, Am = [41, 53, 57, 60], [36, 55, 60, 64], [38, 57, 62, 65], [34, 58, 62, 65], [33, 57, 60, 64]
CHORDS = [(0, Dm), (2, Bb), (4, C), (5, Dm), (7, Bb), (9, C), (10, F), (12, C), (14, Dm), (16, Bb), (18, F), (20, C),
          (22, Dm), (24, Bb), (26, F), (28, Am), (30, Bb), (32, F)]


def chord_at(beat):
    c = CHORDS[0][1]
    for b, ch in CHORDS:
        if beat >= b - 1e-6:
            c = ch
    return c


def music():
    m = v.Bus()
    for i, (b, ch) in enumerate(CHORDS):
        b1 = CHORDS[i + 1][0] if i + 1 < len(CHORDS) else END_BEAT
        m.add(b * BEAT - .05, v.pad([n + 12 for n in ch[1:]], (b1 - b) * BEAT + .45), .1 if b < 10 else .07)
    pattern = [3, 1, 2, 1, 3, 2, 1, 2]
    for e in range(20, 64):                                   # the mallets start with "one job"
        beat = e / 2; ch = chord_at(beat)
        m.add(beat * BEAT, v.pluck(ch[pattern[e % 8]] + 12 + (12 if e % 8 == 0 else 0)), .17, pan=(.35 if e % 2 else -.3))
    for b in range(0, 32):
        t = b * BEAT; ch = chord_at(b)
        if b >= 5:
            m.add(t, v.bass(ch[0] + 12 if ch[0] < 36 else ch[0]), .32)
            for k in range(2):
                m.add(t + k * BEAT / 2, v.shaker(1 if k else .5), .08 if b < 10 else .1, pan=.25)
        if b >= 10:
            m.add(t, v.kick(), .5)
            m.add(t + BEAT * .5, v.pad([n + 12 for n in ch[1:]], .16), .1)      # off-beat chord
            if b % 2 == 1:
                m.add(t, v.snap(), .2, pan=-.1)
    for t, g in [(6.0, .55), (9.6, .45), (15.6, .45)]:
        m.add(t, v.kick(), g)
    for k, note in enumerate([53, 60, 65, 69, 72, 77]):       # the signature chord
        m.add(19.5 + k * .018, v.bell(note + 12, 2.2), .12, pan=(k - 2.5) / 5)
    m.add(19.5, v.bass(41, .9), .4); m.add(19.5, v.kick(), .5)
    return m.b


def effects():
    s = v.Bus()
    for k in range(9):                                        # jobs land on the pile
        t = -0.62 + k * 0.3 + 0.42
        if t > 0:
            s.add(t, v.thud(120 - 6 * k), .24, pan=(-.3 if k % 2 else .3)); s.add(t, v.tick(900 + 60 * k, .008), .08)
    for k in range(9):                                        # everything handed over at once
        s.add(3.3 + k * 0.07, v.pluck(72 + k, .2, .5), .1, pan=-.4 + k * .1)
    for i in range(22):                                       # it rattles
        t = 3.95 + i * .041; s.add(t, v.tick(700 + 400 * v.rng.random(), .006), .03 + .09 * i / 22, pan=v.rng.uniform(-.6, .6))
    s.add(4.9, v.thud(80), .32); s.add(4.9, v.swish(.3, 2600, 600), .14)
    s.add(6.2, v.pluck(81, .7), .22); s.add(6.2, v.pluck(88, .7), .12)   # the one job
    for j in range(8):                                        # the rest fall away
        s.add(7.3 + (7 - j) * .045, v.swish(.5, 1400, 400), .06, pan=(-.5 if j % 2 else .5))
    s.add(7.5, v.swish(.8, 600, 2400), .1); s.add(8.35, v.tick(1800, .015), .14)
    s.add(9.58, v.swish(.45, 500, 3600), .28)                 # the seam opens
    s.add(10.0, v.thud(110), .18); s.add(10.2, v.thud(95), .18)
    for i in range(19):                                       # the draft is written
        s.add(10.5 + i * .105, v.tick(2600 + 250 * (i % 3), .004), .09, pan=-.1 + .02 * i)
    s.add(12.6, v.tick(1900, .012), .12)
    s.add(13.5, v.tick(1500, .02), .2)                        # the owner spots something
    s.add(13.95, v.pluck(79, .5), .2); s.add(13.95, v.tick(2400, .006), .14)
    s.add(14.6, v.tick(2800, .004), .3); s.add(14.61, v.thud(160), .16)  # send
    for k, note in enumerate([77, 81, 84]):
        s.add(14.76 + k * .026, v.bell(note, 1.2), .11, pan=.3)
    for k in range(3):                                        # the list
        s.add(15.6 + k * .09 + .25, v.thud(105 - 8 * k), .22); s.add(15.6 + k * .09, v.swish(.3, 900, 2400), .08)
    s.add(16.3, v.tick(2300, .01), .18); s.add(16.32, v.bell(84, .9), .08)
    s.add(17.4, v.pluck(77, .6), .2); s.add(17.45, v.tick(2000, .008), .12)
    s.add(18.2, v.swish(.5, 700, 2600), .14); s.add(18.68, v.thud(100), .16)   # the list moves up
    n = int(v.SR * .3)
    crunch = np.repeat(v.noise(.3)[::40], 40)[:n] * np.sin(np.pi * np.linspace(0, 1, n))
    s.add(19.18, v.band(crunch, 500, 5000), .14)
    return s.b


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    mu, sf = music(), effects()
    g = .89 / np.abs(mu + sf).max()
    for name, x in [("music", mu * g), ("effects", sf * g), ("mix", v.master(mu + sf))]:
        wavfile.write(os.path.join(out, name + ".wav"), v.SR, (x * 32767).astype(np.int16))
