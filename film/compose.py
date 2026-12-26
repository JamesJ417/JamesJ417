"""Join the rendered tracks into one picture stream.

Outside a composited cut, track A is the finished frame. Inside one, the
outgoing plate (A) and incoming plate (B) are joined with the Cinetic
compositor, and the headline (H) is laid over the result afterwards.

    python compose.py work out/picture.mp4 [--start S --stop S] [--width W]
"""
import argparse, os, subprocess, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".claude", "skills", "cinetic-studio", "scripts"))
import fx  # noqa: E402

FPS = 60
DURATION = 27.6
ROW0, ROWH = 250, 74                      # the report's rows in film.html
CUTS = [                                  # keep in step with CUTS in film.html
    dict(t=3.6, dur=0.5, fx="bands"),
    dict(t=9.0, dur=0.45, fx="split"),
    dict(t=17.4, dur=0.3, fx="coarse"),
]


def load(path, flag=cv2.IMREAD_COLOR):
    im = cv2.imread(path, flag)
    if im is None:
        raise FileNotFoundError(path)
    return im


def join(kind, a, b, u):
    if kind == "bands":
        # Three report rows to a strip, so each strip brings in one plain card whole.
        cuts = [ROW0 + ROWH * k for k in (0, 3, 6, 9)]
        order = [1, 0, .45, .9, 1]               # one per strip, top to bottom
        return fx.bands(a, b, u, cuts=cuts, order=order, lag=.5, direction=-1, blur=36)
    if kind == "split":
        return fx.split(a, b, u, axis="x", pivot=.5, bend=.3, roll=.4)
    if kind == "coarse":
        return fx.coarse_cut(a, b, u, cell=60, origin=(550, 640), peak=.45)
    raise ValueError(kind)


def frame(work, f):
    name = "%05d.png" % f
    a = load(os.path.join(work, "A", name))
    for c in CUTS:
        f0, f1 = round(c["t"] * FPS), round((c["t"] + c["dur"]) * FPS)
        if f0 <= f < f1:
            b = load(os.path.join(work, "B", name))
            out = join(c["fx"], a, b, (f - f0 + 1) / (f1 - f0 + 1))
            h = load(os.path.join(work, "H", name), cv2.IMREAD_UNCHANGED).astype(np.float32)
            al = h[..., 3:4] / 255
            return (out * (1 - al) + h[..., :3] * al + .5).astype(np.uint8)
    return a


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("work"); ap.add_argument("out")
    ap.add_argument("--start", type=float, default=0); ap.add_argument("--stop", type=float, default=DURATION)
    ap.add_argument("--width", type=int, default=1920); ap.add_argument("--crf", type=int, default=15)
    o = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(o.out)), exist_ok=True)
    vf = "scale=%d:-2:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p" % o.width
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1920x1080", "-r", str(FPS), "-i", "-",
         "-vf", vf, "-c:v", "libx264", "-preset", "slow", "-crf", str(o.crf), "-r", str(FPS),
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
         "-movflags", "+faststart", o.out], stdin=subprocess.PIPE)
    for f in range(round(o.start * FPS), round(o.stop * FPS)):
        enc.stdin.write(frame(o.work, f).tobytes())
    enc.stdin.close()
    sys.exit(enc.wait())
