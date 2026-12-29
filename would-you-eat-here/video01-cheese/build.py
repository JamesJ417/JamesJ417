"""Build a quiz video: real clips + words + a real recorded song. No generated sound.

    python3 build.py <version> <clips-dir> <music-dir> <work-dir> <out.mp4> [episode-folder]

An episode folder holds words.html and clips.json. Without one, this builds the cheese video.

1080 x 1920, 24 fps (the clips' own rate). Every cut lands on a beat of the chosen song.
"""
import json, os, subprocess, sys
import cv2, numpy as np
from scipy.io import wavfile
HERE = os.path.dirname(os.path.abspath(__file__)); version, clips, music, work, out = sys.argv[1:6]; os.makedirs(work, exist_ok=True)
EPISODE = os.path.abspath(sys.argv[6]) if len(sys.argv) > 6 else HERE
FPS, W, H = 24, 1080, 1920
# Mixkit track, beats per minute, first beat (s), beats for: question, chicken, beef, three quick shots, answer, end card
SONG, BPM, PHASE, BEATS = {"jazz": ("808", 120, .244, [5, 4, 4, 1, 1, 1, 4, 6]), "funk": ("983", 130, .453, [5, 4, 4, 1, 1, 1, 5, 7]),
                           "hiphop": ("101", 100, .139, [4, 3, 3, 1, 1, 1, 3, 5])}[version]
B = 60 / BPM; E = [round(sum(BEATS[:k]) * B * FPS) / FPS for k in range(9)]; SEC = E[8]
CLIP = [("12171", 0.0, .5, 1.0, 1.05, 1.0), ("42475", 3.75, .41, 1.02, 1.09, 1.12), ("44001", 1.2, .50, 1.02, 1.10, 1.22), ("12171", 2.0, .5, 1.22, 1.25, 1.0),
        ("42475", 4.7, .41, 1.2, 1.23, 1.12), ("44001", 5.0, .50, 1.2, 1.23, 1.22), ("12171", 8.0, .5, 1.18, 1.30, 1.03)]
if EPISODE != HERE: CLIP = json.load(open(os.path.join(EPISODE, "clips.json")))
SHOTS = [(E[k], E[k + 1], *c) for k, c in enumerate(CLIP)]      # clip, start (s), crop centre, zoom from, zoom to, lift


def picture():
    subprocess.run(["node", os.path.join(HERE, "words.js"), os.path.join(work, "w"), str(FPS), str(SEC), json.dumps([E[0], E[1], E[2], E[3], E[6], E[7], E[8]]), str(B), os.path.join(EPISODE, "words.html")], check=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf",
                            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-colorspace", "bt709",
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", os.path.join(work, "picture.mp4")], stdin=subprocess.PIPE)
    f = 0
    def lay(base):
        nonlocal f
        w = cv2.imread(os.path.join(work, "w", "%04d.png" % f), cv2.IMREAD_UNCHANGED).astype(np.float32); a = w[..., 3:4] / 255 if w.shape[2] == 4 else 1.0   # opaque frames have no alpha
        enc.stdin.write((base * (1 - a) + w[..., :3] * a + .5).clip(0, 255).astype(np.uint8).tobytes()); f += 1
    for t0, t1, name, at, cx, z0, z1, lift in SHOTS:
        cap = cv2.VideoCapture(os.path.join(clips, name + ".mp4")); cap.set(cv2.CAP_PROP_POS_FRAMES, round(at * cap.get(cv2.CAP_PROP_FPS)))
        n = round((t1 - t0) * FPS)
        for k in range(n):
            ok, im = cap.read(); assert ok, (name, k)
            h, w = im.shape[:2]; z = z0 + (z1 - z0) * k / n; ch = h / z; cw = ch * W / H
            if cw > w: cw = w / z; ch = cw * H / W
            x = min(max(cx * w - cw / 2, 0), w - cw); y = (h - ch) * .72                      # keep the food, trim the top
            m = np.float32([[W / cw, 0, -x * W / cw], [0, H / ch, -y * H / ch]])
            b = cv2.warpAffine(im, m, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
            b = np.clip(b * lift, 0, 1); b = b + .10 * (b * b * (3 - 2 * b) - b)              # a touch of contrast
            lay(b * 255)
    while f < round(SEC * FPS): lay(np.zeros((H, W, 3), np.float32))
    enc.stdin.close(); assert enc.wait() == 0


def beat_grid(x, sr):
    """Low-end strength of every beat, to find the bar line and where the music lifts."""
    from scipy.signal import butter, sosfilt
    lo = sosfilt(butter(4, 150, "low", fs=sr, output="sos"), x) ** 2
    n = int((len(x) / sr - PHASE) / B) - 1
    at = lambda k: int((PHASE + k * B) * sr)
    kick = np.array([lo[max(0, at(k) - 400):at(k) + 3000].mean() for k in range(n)])
    loud = np.array([np.sqrt((x[at(k):at(k + 4)] ** 2).mean()) for k in range(n - 4)])
    return kick, loud


def sound():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(music, SONG + ".mp3"), "-ac", "2", "-ar", "48000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2); kick, loud = beat_grid(x.mean(1), 48000)
    first = max(range(4), key=lambda r: kick[r::4].mean())                 # which beat of four is the bar line
    lead = sum(BEATS[:6]); best = None                                     # beats before the answer
    for k in range(first, min(len(loud), 130), 4):
        if k - lead < 0 or loud[k - lead] < .25 * loud.max(): continue
        lift = 20 * np.log10(loud[k] / loud[k - 4])
        if best is None or lift > best[0] + .3: best = (lift, k)
    at = PHASE + (best[1] - lead) * B; print(SONG, "bar", first, "lift %.1f dB" % best[0], "song starts at %.2f s" % at)
    a = int(max(0, at) * 48000); y = x[a:a + int(SEC * 48000)].copy(); n = int(.012 * 48000); y[:n] *= np.linspace(0, 1, n)[:, None]
    n = int(1.1 * 48000); y[-n:] *= (np.cos(np.linspace(0, np.pi, n)) * .5 + .5)[:, None]
    wavfile.write(os.path.join(work, "raw.wav"), 48000, y)
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", os.path.join(work, "raw.wav"), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    level = float(m.rsplit("I:", 1)[1].split()[0]); g = -14.5 - level
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(work, "raw.wav"), "-af", f"volume={g:.2f}dB,alimiter=limit=.8:level=false", "-ar", "48000", os.path.join(work, "mix.wav")], check=True)


sound(); picture()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(work, "picture.mp4"), "-i", os.path.join(work, "mix.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "-t", str(SEC), out], check=True)
