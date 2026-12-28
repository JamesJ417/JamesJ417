"""Original score and effects for "The call after closing", synthesised from scratch.

112.5 beats per minute. A bare D minor night with a ringing phone, then the
same material in F major once the text goes out. Times are absolute seconds.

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
BEAT, END_BEAT = 32 / 60, 45

Dm, Bb, Gm, A = [38, 57, 62, 65], [46, 58, 62, 65], [43, 58, 62, 67], [45, 57, 61, 64]
F, C, Bf = [41, 57, 60, 65], [48, 55, 60, 64], [46, 58, 62, 65]
CHORDS = [(0, Dm), (4, Bb), (8, A), (10, Dm), (12, Gm), (14, Bb), (16, A), (17, Dm), (19, C), (21, F), (24, Bf), (27, F), (29, C),
          (32, Bf), (34, C), (36, F), (37, C), (38, F)]


def chord_at(beat):
    return [ch for b, ch in CHORDS if beat >= b - 1e-6][-1]


def music():
    m = v.Bus()
    for i, (b, ch) in enumerate(CHORDS):
        b1 = CHORDS[i + 1][0] if i + 1 < len(CHORDS) else END_BEAT - 1
        m.add(max(0, b * BEAT - .05), v.pad([n + (0 if b < 21 else 12) for n in ch[1:]], (b1 - b) * BEAT + .45), .1 if b < 21 else .07)
    for b in range(0, 38):
        t, ch = b * BEAT, chord_at(b)
        if b in (8, 9, 17, 18):                                         # the room goes quiet
            continue
        m.add(t, v.tick(1300, .015), .1, pan=.25)                       # a wall clock
        m.add(t + BEAT / 2, v.tick(1000, .015), .07, pan=.25)
        if 10 <= b < 17:
            m.add(t, v.bass(ch[0], .4), .3)
            m.add(t + BEAT * .75, v.pluck(ch[1 + b % 3] + 12, .6, .5), .13, pan=-.25)
        if b >= 21:                                                     # the turn: the beat arrives with the text
            m.add(t, v.kick(), .46); m.add(t, v.bass(ch[0] if ch[0] < 47 else ch[0] - 12, .45), .34)
            m.add(t + BEAT * .75, v.bass(ch[0] if ch[0] < 47 else ch[0] - 12, .2), .16)
            if b % 2 == 0:
                m.add(t, v.snap(), .17, pan=-.1)
            for k in range(2):
                m.add(t + (k + .5) * BEAT / 2, v.shaker(.8), .07, pan=.35)
            for k, step in enumerate([3, 1, 2]):                        # three notes against four
                m.add(t + k * BEAT / 3, v.pluck(ch[step] + 12, .6), .14, pan=(k - 1) * .35)
    z = 38 * BEAT + .3
    for k, n in enumerate([53, 60, 65, 69, 72, 77]):
        m.add(z + k * .022, v.bell(n + 12, 2.6), .12, pan=(k - 2.5) / 5)
    m.add(z, v.bass(41, .9), .4); m.add(z, v.kick(), .5)
    return m.b


def ring(dur=.62):                                                      # an old bell ringer: two gongs, struck in turn
    n = int(v.SR * dur); t = np.arange(n) / v.SR; x = np.zeros(n)
    for k in range(int(dur * 25)):
        i = int(k * v.SR / 25); u = t[: n - i]; f = 1180 if k % 2 else 1420
        x[i:] += np.exp(-u * 16) * (np.sin(2 * np.pi * f * u) + .4 * np.sin(2 * np.pi * f * 2.71 * u) * np.exp(-u * 30))
    return x * np.minimum(1, t / .01) * np.minimum(1, (dur - t) / .06) * .4


def effects():
    s = v.Bus()
    for k in range(4):
        s.add(k * 2 * BEAT, ring(), .3 if k else .36, pan=-.12)
    s.add(4 * BEAT - .06, v.swish(.3, 1800, 500), .1)                   # out to the street
    s.add(8 * BEAT, v.thud(75), .4); s.add(8 * BEAT + .05, v.pluck(57, .8, .4), .18); s.add(8 * BEAT + .24, v.pluck(53, .9, .4), .18)
    s.add(10 * BEAT - .02, v.swish(.45, 500, 3400), .24)
    g = 12.7 * BEAT
    s.add(11.9 * BEAT, v.swish(.4, 600, 2200), .1)                      # the list slides up
    s.add(g, v.swish(.42, 2400, 900), .14, pan=-.4); s.add(g + .42, v.thud(130), .2, pan=-.3)
    s.add(g + .42, ring(.26), .1, pan=-.4)                 # someone else's phone
    s.add(14 * BEAT, v.thud(110), .3); s.add(14 * BEAT, v.pluck(62, .6), .2); s.add(14 * BEAT + .1, v.pluck(65, .6), .16)
    s.add(17 * BEAT - .02, v.swish(.5, 4200, 500), .28)                 # rewound
    for b in (17.5, 19):
        s.add(b * BEAT, ring(.3), .08)
    s.add(21 * BEAT - .3, v.swish(.3, 700, 3000), .16, pan=-.2)
    for k, n in enumerate([72, 77, 81]):                                # the text goes out
        s.add(21 * BEAT + k * .06, v.bell(n, 1.3), .14, pan=-.35 + k * .2)
    s.add(21 * BEAT, v.thud(140), .24)
    s.add(27 * BEAT, v.pluck(77, .5), .24, pan=.4); s.add(27 * BEAT + .09, v.pluck(84, .5), .2, pan=.4); s.add(27 * BEAT, v.thud(170), .18, pan=.3)
    s.add(32 * BEAT - .02, v.swish(.5, 500, 4200), .28); s.add(32 * BEAT + .1, v.rise(.3, 65, 77), .08)     # the shutter opens
    for k in range(3):
        s.add(32 * BEAT + .35 + k * BEAT * .75, v.tick(2100, .01), .2, pan=-.3)
    s.add(35 * BEAT, v.tick(2600, .005), .34); s.add(35 * BEAT, v.thud(150), .24); s.add(35 * BEAT + .06, ring(.35), .12, pan=.3)
    s.add(35.25 * BEAT, v.swish(.5, 700, 3000), .12)
    n = int(v.SR * .3)
    crunch = np.repeat(v.noise(.3)[::40], 40)[:n] * np.sin(np.pi * np.linspace(0, 1, n))
    s.add(38 * BEAT - .02, v.band(crunch, 500, 5000), .12)
    return s.b


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    mu, sf = music(), effects()
    g = .89 / np.abs(mu + sf).max()
    for name, x in [("music", mu * g), ("effects", sf * g), ("mix", v.master(mu + sf))]:
        wavfile.write(os.path.join(out, name + ".wav"), v.SR, (x * 32767).astype(np.int16))
