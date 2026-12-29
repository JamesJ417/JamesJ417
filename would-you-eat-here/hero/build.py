"""Build the main video: real clips, the site's own meter and notes, a recorded song, recorded kitchen sounds.

    python3 build.py <rnb|pop> <clips-dir> <music-dir> <sfx-dir> <work-dir> <out.mp4> [<kitchen-only-out.mp4>]

1080 x 1920, 24 fps. Cuts land on the song's beats. Nothing in the sound is generated.
"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np
from scipy.io import wavfile
HERE = os.path.dirname(os.path.abspath(__file__)); version, clips, music, sfx, work, out = sys.argv[1:7]; os.makedirs(work, exist_ok=True)
FPS, W, H, SR = 24, 1080, 1920, 48000
# Mixkit track, beats per minute, first beat (s), beats for: hook, note 1, note 2, note 3, fixed, meter, promise, end card
SONG, BPM, PHASE, BEATS = {"rnb": ("1094", 100, .012, [5, 4, 4, 5, 4, 6, 5, 6]), "pop": ("158", 120, .023, [6, 5, 5, 6, 5, 7, 6, 7])}[version]
B = 60 / BPM; T = [round(sum(BEATS[:k]) * B * FPS) / FPS for k in range(9)]; SEC = T[8]; YES = T[5] + 3 * B
# from, to, clip, start (s), crop centre, zoom from, zoom to, lift
SHOTS = [(T[0], T[1], "12166", .62, .5, 1.0, 1.03, 1.05), (T[1], T[2], "43011", 4.0, .52, 1.0, 1.05, 1.2), (T[2], T[3], "40522", .3, .42, 1.0, 1.05, 1.08),
         (T[3], T[4], "43055", .5, .62, 1.0, 1.06, 1.08), (T[4], T[5], "40522", 6.0, .42, 1.0, 1.05, 1.08), (T[5], YES, "12166", 5.0, .5, 1.03, 1.08, 1.05),
         (YES, T[6], "2433", 1.5, .5, 1.0, 1.06, 1.0), (T[6], T[7], "42469", 2.0, .6, 1.0, 1.06, 1.25)]


def run(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


def picture():
    subprocess.run(["node", os.path.join(HERE, "../video01-cheese/words.js"), os.path.join(work, "w"), str(FPS), str(SEC), json.dumps(T), str(B), os.path.join(HERE, "words.html")], check=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf",
                            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-colorspace", "bt709",
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", os.path.join(work, "picture.mp4")], stdin=subprocess.PIPE)
    f = 0
    def lay(base):
        nonlocal f
        w = cv2.imread(os.path.join(work, "w", "%04d.png" % f), cv2.IMREAD_UNCHANGED).astype(np.float32); a = w[..., 3:4] / 255 if w.shape[2] == 4 else 1.0
        enc.stdin.write((base * (1 - a) + w[..., :3] * a + .5).clip(0, 255).astype(np.uint8).tobytes()); f += 1
    for t0, t1, name, at, cx, z0, z1, lift in SHOTS:
        cap = cv2.VideoCapture(os.path.join(clips, name + ".mp4")); cap.set(cv2.CAP_PROP_POS_FRAMES, round(at * cap.get(cv2.CAP_PROP_FPS))); n = round(t1 * FPS) - f
        for k in range(n):
            ok, im = cap.read(); assert ok, (name, k)
            h, w = im.shape[:2]; z = z0 + (z1 - z0) * k / n; ch = h / z; cw = ch * W / H
            if cw > w: cw = w / z; ch = cw * H / W
            x = min(max(cx * w - cw / 2, 0), w - cw); y = (h - ch) * .72
            b = cv2.warpAffine(im, np.float32([[W / cw, 0, -x * W / cw], [0, H / ch, -y * H / ch]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
            b = np.clip(b * lift, 0, 1); lay((b + .10 * (b * b * (3 - 2 * b) - b)) * 255)
    while f < round(SEC * FPS): lay(np.zeros((H, W, 3), np.float32))
    enc.stdin.close(); assert enc.wait() == 0


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def song():
    """Start on a bar line, where the music lifts as the 'Fixed on the spot' stamp lands."""
    x = load(os.path.join(music, SONG + ".mp3")); m = x.mean(1); at = lambda k: int((PHASE + k * B) * SR); lead = sum(BEATS[:4])
    n = int((len(m) / SR - PHASE) / B) - 5; loud = np.array([np.sqrt((m[at(k):at(k + 4)] ** 2).mean()) for k in range(n)]); best = None
    for k in range(lead, min(n, 150)):
        if (k - lead) % 4 or at(k - lead) + int(SEC * SR) > len(x) or loud[k - lead] < .3 * loud.max(): continue
        lift = 20 * np.log10(loud[k] / loud[k - 4])
        if best is None or lift > best[0] + .3: best = (lift, k)
    a = at(best[1] - lead); print(SONG, "lift %.1f dB, song starts at %.2f s" % (best[0], a / SR)); y = x[a:a + int(SEC * SR)]
    return y / np.sqrt((y ** 2).mean()) * .13


def kitchen(bed):
    """Recorded sounds, each placed so its loudest moment meets the picture."""
    y = np.zeros((int(SEC * SR), 2), np.float32)
    def put(name, t, level, skip=0, dur=None, fade=.05):
        x = load(os.path.join(sfx, name + ".mp3"))[int(skip * SR):]; x = x[:int(dur * SR)] if dur else x
        x = x / abs(x).max() * level; pk = 0 if dur else int(abs(x).max(1).argmax()); n = int(fade * SR); x[-n:] *= np.linspace(1, 0, n)[:, None]
        if dur: x[:n] *= np.linspace(0, 1, n)[:, None]
        a = int(t * SR) - pk; x = x[max(0, -a):]; a = max(0, a); x = x[:len(y) - a]; y[a:a + len(x)] += x
    if bed: put("121", 0, .16, 1.0, SEC, .6)                       # a pan frying, low, all the way through
    put("2933", 1.55, .55)                                         # the plate goes down
    put("132", T[1] + .1, .34); put("133", T[2] + .1, .34); put("3135", T[3] + .1, .55)   # each note lands, the third one heavier
    put("931", T[4], .50)                                          # service bell: fixed
    put("2935", T[5] + .12, .34); put("1791", YES, .36)            # the meter card, then "Yes"
    put("2531", T[7] + 2 * B, .30, 0, 3 * B, .08); put("1117", T[7] + 5 * B + .12, .34)   # typing, then the tap
    return y


def master(y, name, target=-14.5):
    n = int(1.0 * SR); y = y.copy(); y[-n:] *= (np.cos(np.linspace(0, np.pi, n)) * .5 + .5)[:, None]; n = int(.012 * SR); y[:n] *= np.linspace(0, 1, n)[:, None]
    raw = os.path.join(work, name + "-raw.wav"); wavfile.write(raw, SR, y.astype(np.float32))
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    run("-i", raw, "-af", f"volume={target - float(m.rsplit('I:', 1)[1].split()[0]):.2f}dB,alimiter=limit=.77:level=false", "-ar", str(SR), os.path.join(work, name + ".wav"))


def mux(name, path): run("-i", os.path.join(work, "picture.mp4"), "-i", os.path.join(work, name + ".wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-t", str(SEC), path)


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as ex:
        pic = ex.submit(picture); s = song(); wavfile.write(os.path.join(work, "song.wav"), SR, s); master(s + kitchen(False), "mix")
        if len(sys.argv) > 7: master(kitchen(True), "kitchen", -17)
        pic.result()
    mux("mix", out)
    if len(sys.argv) > 7: mux("kitchen", sys.argv[7])
    print("cuts", T, "yes", YES)
