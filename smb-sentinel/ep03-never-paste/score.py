"""Original score and effects for "What never to paste into AI", synthesised from scratch.

Slower and more guarded than the first two (90 beats per minute, A minor
resolving to C). Times are absolute seconds on the picture's timeline.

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
BEAT, END_BEAT = 2 / 3, 36

Am, F, G, C = [45, 57, 60, 64], [41, 53, 57, 60], [43, 55, 59, 62], [48, 55, 60, 64]
CHORDS = [(0, Am), (2, F), (4, G), (5, Am), (7, F), (9, C), (10, Am), (12, F), (14, G), (15, F), (17, C), (19, G), (21, Am), (23, F),
          (25, C), (27, G), (29, F), (31, C)]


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
        m.add(b * BEAT - .05, v.pad([n + 12 for n in ch[1:]], (b1 - b) * BEAT + .45), .09 if b < 15 else .065)
    for b in range(0, 31):
        t = b * BEAT; ch = chord_at(b)
        m.add(t, v.bass(ch[0] - 12 if ch[0] > 44 else ch[0], .55), .3)                 # a steady low pulse
        m.add(t + BEAT / 2, v.bass(ch[0] - 12 if ch[0] > 44 else ch[0], .25), .12)
        for k in range(4):                                                              # sixteenth shaker, soft
            m.add(t + k * BEAT / 4, v.shaker(1 if k == 2 else .45), .06, pan=.3)
        if b >= 15:                                                                     # it opens up once things are safe
            m.add(t, v.kick(), .46)
            if b % 2 == 1:
                m.add(t, v.snap(), .18, pan=-.1)
            for k, step in enumerate([1, 2, 3, 2]):
                m.add(t + k * BEAT / 4, v.pluck(ch[step] + 12 + (12 if k == 2 else 0), .5), .13, pan=(-.35 if k % 2 else .3))
        else:
            m.add(t, v.pluck(ch[2] + 12, .9, .6), .15, pan=-.25)
            if b % 2:
                m.add(t + BEAT / 2, v.pluck(ch[1] + 12, .7, .6), .1, pan=.3)
    for t, g in [(10.0, .55), (50 / 3, .5)]:
        m.add(t, v.kick(), g)
    z = 31 * BEAT + .3
    for k, note in enumerate([48, 55, 60, 64, 67, 72]):       # the signature chord
        m.add(z + k * .018, v.bell(note + 12, 2.4), .12, pan=(k - 2.5) / 5)
    m.add(z, v.bass(36, .9), .4); m.add(z, v.kick(), .5)
    return m.b


def effects():
    s = v.Bus()
    for k, T in enumerate([-0.25, 5 * BEAT, 10 * BEAT]):      # three things reach the gate and are turned back
        tc = T + .8
        if T > 0:
            s.add(T, v.swish(.7, 2200, 700), .12)
        s.add(tc, v.thud(70), .42); s.add(tc, v.tick(900, .02), .2)
        s.add(tc + .02, v.pluck(63, .5, .4), .16); s.add(tc + .16, v.pluck(62, .7, .4), .16)   # a falling half step: no
        s.add(tc + .34, v.tick(1900, .008), .16, pan=.4)
        s.add(T + 2.45, v.swish(.42, 900, 2800), .12, pan=-.5 + .5 * k); s.add(T + 2.78, v.tick(2300, .006), .14, pan=-.5 + .5 * k)
    s.add(9.98, v.swish(.5, 600, 4000), .26)                  # bands
    for k, tm in enumerate([11.0, 11.8, 12.6]):               # each detail is swapped for a stand-in
        s.add(tm - .3, v.tick(1500, .02), .16); s.add(tm, v.pluck(76 + 2 * k, .5), .2, pan=-.2 + .2 * k); s.add(tm, v.tick(2500, .006), .12)
    s.add(13.0, v.bell(84, .9), .07)
    s.add(14.33, v.swish(.58, 1800, 700), .12)
    for k, note in enumerate([72, 76, 79, 84]):               # it passes
        s.add(14.9 + k * .05, v.bell(note, 1.3), .11, pan=(k - 1.5) / 4)
    s.add(14.9, v.swish(.55, 700, 3200), .14); s.add(15.32, v.thud(130), .16); s.add(15.34, v.tick(2800, .004), .2)
    s.add(50 / 3 - .02, v.swish(.45, 500, 3600), .26)         # the seam opens on the settings
    s.add(17.15, v.thud(100), .18)
    s.add(18.3, v.tick(2600, .005), .32); s.add(18.34, v.thud(170), .18)   # the switch
    s.add(18.52, v.bell(79, 1.0), .1); s.add(18.55, v.bell(84, 1.0), .08)
    n = int(v.SR * .3)
    crunch = np.repeat(v.noise(.3)[::40], 40)[:n] * np.sin(np.pi * np.linspace(0, 1, n))
    s.add(31 * BEAT - .02, v.band(crunch, 500, 5000), .13)
    return s.b


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    mu, sf = music(), effects()
    g = .89 / np.abs(mu + sf).max()
    for name, x in [("music", mu * g), ("effects", sf * g), ("mix", v.master(mu + sf))]:
        wavfile.write(os.path.join(out, name + ".wav"), v.SR, (x * 32767).astype(np.int16))
