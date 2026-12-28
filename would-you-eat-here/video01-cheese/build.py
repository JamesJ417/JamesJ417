"""Build the cheese video: real clips + words + original score.  python3 build.py <clips-dir> <work-dir> <out.mp4>

13 s, 1080 x 1920, 24 fps (the clips' own rate), 120 beats per minute, every cut on a beat.
"""
import importlib.util, os, subprocess, sys
import cv2, numpy as np
from scipy.io import wavfile
HERE = os.path.dirname(os.path.abspath(__file__)); clips, work, out = sys.argv[1:4]; os.makedirs(work, exist_ok=True)
FPS, SEC, W, H = 24, 13.0, 1080, 1920
# film start, film end, clip, clip start (s), crop centre x (0-1), zoom from, zoom to, lift
SHOTS = [(0, 2.5, "12171", 0.0, .5, 1.0, 1.05, 1.0), (2.5, 4.5, "42475", 3.75, .41, 1.02, 1.09, 1.12), (4.5, 6.5, "44001", 1.2, .50, 1.02, 1.10, 1.22),
         (6.5, 7.0, "12171", 2.0, .5, 1.22, 1.25, 1.0), (7.0, 7.5, "42475", 4.7, .41, 1.2, 1.23, 1.12), (7.5, 8.0, "44001", 5.0, .50, 1.2, 1.23, 1.22),
         (8.0, 10.0, "12171", 8.0, .5, 1.18, 1.30, 1.03)]


def picture():
    if "--keep-words" not in sys.argv: subprocess.run(["node", os.path.join(HERE, "words.js"), os.path.join(work, "w"), str(FPS), str(SEC)], check=True)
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


def sound():
    sp = importlib.util.spec_from_file_location("voices", os.path.join(HERE, "..", "..", "film", "score.py")); v = importlib.util.module_from_spec(sp); sp.loader.exec_module(v)
    v.DURATION = SEC; v.N = int(v.SR * SEC); B = .5; m, s = v.Bus(), v.Bus()
    roots = [40, 40, 40, 40, 40, 45, 45, 45, 45, 47, 47, 47, 47, 47, 47, 47, 40, 40, 45, 47]
    for b in range(20):
        t, r = b * B, roots[b]
        if 13 <= b < 16:                                                    # hold the breath before the answer
            m.add(t, v.kick(), .4); m.add(t, v.tick(1500, .02), .16); m.add(t + B / 2, v.tick(1900, .02), .14); continue
        m.add(t, v.bass(r, .3), .42); m.add(t + B * .75, v.bass(r + 12, .14), .2)
        if b % 2: m.add(t, v.snap(), .3)
        else: m.add(t, v.kick(), .55)
        for k in range(2): m.add(t + (k + .5) * B / 2, v.shaker(.7), .08, pan=.3)
        m.add(t + B / 2, v.pluck(r + 24 + [0, 3, 7, 10][b % 4] + (1 if b >= 16 and b % 4 == 1 else 0), .4), .17, pan=-.25)
    for b, ch in ((20, [52, 64, 68, 71]), (22, [57, 64, 69, 73]), (23.5, [52, 64, 68, 76])):
        for k, n in enumerate(ch): m.add(b * B + k * .02, v.pluck(n + 12, 1.3), .15, pan=(k - 1.5) / 3)
        m.add(b * B, v.bass(ch[0] - 12, .6), .4); m.add(b * B, v.kick(), .4)
    s.add(1.0, v.pluck(83, .3), .22); s.add(1.0, v.thud(180), .15)          # hint
    for t in (2.5, 4.5): s.add(t - .1, v.swish(.25, 700, 3000), .2)
    for t in (3.5, 5.5): s.add(t, v.pluck(55, .35, .4), .3); s.add(t + .13, v.pluck(51, .5, .4), .3)   # wrong
    for k, t in enumerate((6.5, 7.0, 7.5)): s.add(t, v.thud(100 + 25 * k), .32); s.add(t, v.tick(2400, .01), .2)
    s.add(7.4, v.rise(.6, 64, 76), .12); s.add(8, v.thud(80), .5)
    for k, n in enumerate([76, 80, 83, 88]): s.add(8 + k * .05, v.bell(n, 1.6), .15, pan=(k - 1.5) / 3)
    s.add(9.85, v.swish(.3, 900, 3400), .18); s.add(10.75, v.pluck(88, .4), .2)
    x = v.master(m.b + s.b); x = x * .82 / np.abs(x).max()
    x[-int(.25 * v.SR):] *= np.linspace(1, 0, int(.25 * v.SR)).reshape((-1,) + (1,) * (x.ndim - 1))
    wavfile.write(os.path.join(work, "mix.wav"), v.SR, (x * 32767).astype(np.int16))


sound(); picture()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(work, "picture.mp4"), "-i", os.path.join(work, "mix.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "-t", str(SEC), out], check=True)
