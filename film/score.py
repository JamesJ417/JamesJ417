"""Original score and sound effects for the film, synthesised from scratch.

Nothing here is sampled or licensed from anyone: every sound is arithmetic.
Times are absolute seconds on the picture's timeline (see film.html).

    python score.py work/audio      -> music.wav, effects.wav, mix.wav (48 kHz stereo)
"""
import os, sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
DURATION = 27.6
BEAT = 0.6                                   # 100 beats per minute
N = int(SR * DURATION)
rng = np.random.default_rng(7)


def hz(n):                                   # MIDI note to frequency
    return 440.0 * 2 ** ((n - 69) / 12)


def env(n, a, d):                            # attack then exponential decay, in seconds
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)


def band(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def low(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, fs=SR, output="sos"), x)


def high(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, btype="high", fs=SR, output="sos"), x)


class Bus:
    def __init__(self):
        self.b = np.zeros((N, 2))

    def add(self, t, x, gain=1.0, pan=0.0):
        i = int(round(t * SR))
        if i >= N or i + len(x) <= 0:
            return
        x = x[max(0, -i):]; i = max(0, i); x = x[: N - i]
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        self.b[i:i + len(x), 0] += x * gain * l * 1.414
        self.b[i:i + len(x), 1] += x * gain * r * 1.414


# ------------------------------------------------------------------ voices
def pluck(note, dur=0.9, bright=1.0):        # mallet: sine partials with fast upper decay
    n = int(SR * dur); t = np.arange(n) / SR; f = hz(note)
    x = np.sin(2 * np.pi * f * t) * env(n, .002, .32)
    x += .45 * bright * np.sin(2 * np.pi * 2 * f * t) * env(n, .002, .14)
    x += .22 * bright * np.sin(2 * np.pi * 4.02 * f * t) * env(n, .001, .05)
    return x


def bell(note, dur=2.4):
    n = int(SR * dur); t = np.arange(n) / SR; f = hz(note)
    x = sum(a * np.sin(2 * np.pi * f * r * t) * env(n, .002, d)
            for r, a, d in [(1, 1, .9), (2.0, .5, .55), (3.01, .25, .3), (4.2, .12, .16)])
    return x


def pad(notes, dur):
    n = int(SR * dur); t = np.arange(n) / SR
    x = np.zeros(n)
    for note in notes:
        for det in (-.07, .06):
            f = hz(note + det)
            x += sum(np.sin(2 * np.pi * f * k * t + k) / k ** 1.7 for k in range(1, 6))
    a = np.minimum(1, t / .35) * np.minimum(1, (dur - t) / .5).clip(0)
    return low(x, 1500) * a / len(notes)


def bass(note, dur=.5):
    n = int(SR * dur); t = np.arange(n) / SR; f = hz(note)
    return (np.sin(2 * np.pi * f * t) + .3 * np.sin(4 * np.pi * f * t)) * env(n, .006, .28)


def kick():
    n = int(SR * .3); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(48 + 80 * np.exp(-t / .035)) / SR
    return np.sin(ph) * np.exp(-t / .11)


def noise(dur):
    return rng.standard_normal(int(SR * dur))


def shaker(g=1.0):
    x = high(noise(.07), 6000) * env(int(SR * .07), .004, .018)
    return x * g


def snap():
    x = band(noise(.12), 1400, 5200) * env(int(SR * .12), .001, .03)
    return x


def tick(f=2400, d=.012):
    n = int(SR * .06); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) + .5 * band(noise(.06), f * .7, f * 1.6)[:n]) * env(n, .0005, d)


def swish(dur, f0, f1, q=.5):                # filtered noise sweep, a sheet or card moving
    n = int(SR * dur); x = noise(dur); out = np.zeros(n); step = 256
    for i in range(0, n, step):
        f = f0 * (f1 / f0) ** (i / n)
        seg = x[max(0, i - step): i + step]
        out[i:i + step] = band(seg, f * (1 - q / 2), f * (1 + q))[-min(step, n - i) - (0 if i else 0):][: min(step, n - i)]
    t = np.arange(n) / n
    return out * np.sin(np.pi * t) ** 1.5


def thud(f=90):
    n = int(SR * .22); t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t * (1 + .6 * np.exp(-t / .02))) * np.exp(-t / .05) + .25 * low(noise(.22), 900) * np.exp(-t / .015)


def rise(dur, n0, n1):
    n = int(SR * dur); t = np.arange(n) / n
    f = hz(n0) * (hz(n1) / hz(n0)) ** (1 - (1 - t) ** 3)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) + .3 * np.sin(2 * ph)) * np.sin(np.pi * t ** .7) ** 1.2


# ------------------------------------------------------------------ music
D, A, Bm, G, Fsm = [50, 57, 62, 66], [45, 57, 61, 64], [47, 59, 62, 66], [43, 55, 59, 62], [42, 54, 57, 61]
CHORDS = [(0, Bm), (2, G), (4, A), (6, D), (8, A), (10, Bm), (12, G), (14, A), (15, D), (17, Fsm), (19, G), (21, A),
          (23, Bm), (25, G), (27, A), (29, D), (31, A), (33, Bm), (35, G), (37, G), (39, A), (41, D)]
END_BEAT = 46


def chord_at(beat):
    c = CHORDS[0][1]
    for b, ch in CHORDS:
        if beat >= b - 1e-6:
            c = ch
    return c


def music():
    m = Bus()
    # pads
    for i, (b, ch) in enumerate(CHORDS):
        b1 = CHORDS[i + 1][0] if i + 1 < len(CHORDS) else END_BEAT
        quiet = b < 6 or 37 <= b < 41
        m.add(b * BEAT - .05, pad([n + 12 for n in ch[1:]], (b1 - b) * BEAT + .45), .1 if quiet else .075)
    # mallet arpeggio on eighth notes
    pattern = [1, 2, 3, 2, 1, 3, 2, 3]
    for e in range(0, END_BEAT * 2):
        beat = e / 2; t = beat * BEAT
        if beat >= 41:
            break
        ch = chord_at(beat)
        sparse = beat < 6 or 37 <= beat < 41
        if sparse and e % 2:
            continue
        note = ch[pattern[e % 8]] + 12 + (12 if (e % 8 in (2, 5) and beat >= 15 and not sparse) else 0)
        m.add(t, pluck(note, bright=.7 if sparse else 1), .2 if sparse else .17, pan=(-.35 if e % 2 else .3))
    # bass, kick, shaker and snaps carry the middle of the film
    for b in range(6, 37):
        t = b * BEAT; ch = chord_at(b)
        thin = 23 <= b < 25                       # a breath when the three levels arrive
        m.add(t, bass(ch[0] - 12 if ch[0] > 46 else ch[0]), .34)
        if not thin:
            m.add(t + BEAT * .5, bass(ch[0] if ch[0] <= 46 else ch[0] - 12, .3), .2)
            m.add(t, kick(), .5)
            if b % 2 == 1:
                m.add(t, snap(), .2, pan=.1)
        for k in range(2):
            m.add(t + k * BEAT / 2, shaker(1 if k else .55), .1 if b >= 15 else .07, pan=-.25)
    # arrivals
    for t, g in [(3.6, .55), (9.0, .4), (17.4, .5)]:
        m.add(t, kick(), g)
    # the signature: one held chord
    for k, note in enumerate([50, 57, 62, 66, 69, 74]):
        m.add(24.6 + k * .018, bell(note + 12, 3.0), .12, pan=(k - 2.5) / 5)
    m.add(24.6, bass(38, .9), .4); m.add(24.6, kick(), .5)
    m.add(24.55, pad([62, 66, 69, 74], 3.0), .1)
    return m.b


# ------------------------------------------------------------------ effects
def effects():
    s = Bus()
    # the report brakes: one tick per row passing the frame (same curve as scene1)
    tt = np.linspace(0, 1.55, 4000)
    off = (1 - (1 - (1 - tt / 1.55) ** 5)) * 2220
    rows = off / 74
    for k in range(1, 30):
        i = np.argmin(np.abs(rows - k)); t = tt[i]
        s.add(t, tick(1500 + 40 * k, .006), .05 + .10 * (1 - k / 30), pan=.1)
    s.add(0, swish(1.3, 3200, 500) * np.linspace(1, 0, int(SR * 1.3)) ** .6, .16)
    # three lines are picked out
    for k, f in enumerate([1900, 1600, 1350]):
        s.add(2.25 + k * .13 + .05, tick(f, .02), .26, pan=-.3)
    # rows leave, plain English arrives
    s.add(3.55, swish(.6, 600, 4200), .3); s.add(3.72, swish(.45, 900, 5200), .2, pan=.4)
    for k in range(3):
        s.add(4.12 + k * .07, thud(120 - k * 12), .16, pan=-.2 + k * .2)
    for k in range(3):                                                    # each line is marked
        s.add(4.62 + k * .42, swish(.26, 1500, 3400), .1, pan=-.2 + .2 * k)
    for t0 in (20.08, 21.0):                                              # two more passes over the map
        s.add(t0, swish(.85, 900, 2600, q=.8), .09, pan=-.3)
    # the notes gather into the ring, the ring fills, the answer lands
    for k, note in enumerate([74, 78, 81]):
        s.add(6.28 + k * .09, pluck(note, .4), .16, pan=-.4 + .3 * k)
        s.add(6.92 + k * .09, tick(2600 + 300 * k, .01), .14)
    s.add(6.95, rise(1.05, 62, 81), .07)
    for k, note in enumerate([74, 78, 81, 86]):
        s.add(7.94 + k * .028, bell(note, 1.6), .13, pan=(k - 1.5) / 4)
    s.add(7.94, thud(110), .2)
    # the seam opens on the search
    s.add(8.98, swish(.5, 500, 3600), .3)
    for k, t in enumerate([9.78, 9.92, 10.08, 10.22]):
        s.add(t, tick(3100 + 150 * (k % 2), .005), .2, pan=-.15); s.add(t, thud(210), .05)
    s.add(10.36, swish(.25, 1200, 2600), .12)
    for k in range(4):
        s.add(10.44 + k * .06, tick(1700 + 90 * k, .008), .07)
    s.add(11.15, tick(2000, .012), .14)
    s.add(11.72, tick(2800, .004), .3); s.add(11.73, thud(160), .16)
    s.add(11.88, swish(.42, 700, 3800), .26)
    s.add(12.3, rise(.85, 66, 86), .06)
    for k, note in enumerate([78, 81, 86]):
        s.add(13.12 + k * .026, bell(note, 1.2), .1, pan=.35)
    # three cards land
    for k in range(3):
        s.add(13.8 + k * .1 + .2, thud(100 - 8 * k), .24, pan=-.5 + .5 * k)
        s.add(13.8 + k * .1, swish(.3, 900, 2400), .1, pan=-.5 + .5 * k)
    s.add(15.5, thud(75), .2, pan=-.5)
    s.add(16.03, thud(140), .3); s.add(16.03, tick(2300, .006), .25)       # the stamp
    # resolution cut, then the counties fill from the Panhandle to the Keys
    crunch = np.repeat(noise(.3)[::40], 40)[: int(SR * .3)] * np.sin(np.pi * np.linspace(0, 1, int(SR * .3)))
    s.add(17.38, band(crunch, 500, 5000), .14)
    for k in range(67):
        o = k / 66
        t = 17.55 + 1.75 * (o * .82 + .09)
        s.add(t, pluck(86 + int(7 * o), .12, .4), .035, pan=-.6 + 1.0 * o)
    s.add(19.3, tick(1500, .02), .16, pan=.4)
    for k in range(3):
        s.add(19.3 + k * .16, tick(2000 + 150 * k, .008), .1, pan=.4)
    # the shore
    wash = swish(2.6, 500, 1500, q=.9)
    s.add(22.1, wash * np.linspace(1, .4, len(wash)), .2)
    s.add(22.55, swish(1.6, 1800, 700, q=.9), .08, pan=-.4)
    s.add(24.45, swish(.4, 800, 3000), .14)
    return s.b


def master(x, peak=.89):
    x = np.tanh(x * 1.1) / 1.1                 # gentle ceiling
    fade = int(SR * .9)
    x[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    return x / max(1e-9, np.abs(x).max()) * peak


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "work/audio"
    os.makedirs(out, exist_ok=True)
    mu, sf = music(), effects()
    g = .89 / np.abs(mu + sf).max()
    for name, x in [("music", mu * g), ("effects", sf * g), ("mix", master(mu + sf))]:
        wavfile.write(os.path.join(out, name + ".wav"), SR, (x * 32767).astype(np.int16))
    print("wrote", out)
