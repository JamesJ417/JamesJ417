"""Join an episode's rendered tracks into one picture stream.

Outside a composited cut, track A is the finished frame. Inside one, the
outgoing plate (A) and incoming plate (B) are joined with the Cinetic
compositor and the headline (H) is laid over the result.

    python compose.py work picture.mp4 --size 1080x1920 --seconds 21.6 \
        --cut 9.6:0.4:split:y:0.396 --cut 19.2:0.3:coarse:540:800
"""
import argparse, os, subprocess, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".claude", "skills", "cinetic-studio", "scripts"))
import fx  # noqa: E402

FPS = 60


def load(path, flag=cv2.IMREAD_COLOR):
    im = cv2.imread(path, flag)
    if im is None:
        raise FileNotFoundError(path)
    return im


def join(cut, a, b, u):
    kind, args = cut[2], cut[3:]
    if kind == "split":                    # axis, pivot
        return fx.split(a, b, u, axis=args[0], pivot=float(args[1]), bend=.3, roll=.4)
    if kind == "bands":                    # axis, strips, direction
        n, size = int(args[1]), a.shape[0] if args[0] == "x" else a.shape[1]
        order = [(k * 0.37) % 1 for k in range(n)]
        return fx.bands(a, b, u, cuts=[size * k // n for k in range(1, n)], order=order, lag=.45, direction=int(args[2]), axis=args[0], blur=30)
    if kind == "coarse":                   # origin x, origin y
        return fx.coarse_cut(a, b, u, cell=54, origin=(int(args[0]), int(args[1])), peak=.45)
    raise ValueError(kind)


def frame(work, f, cuts):
    name = "%05d.png" % f
    a = load(os.path.join(work, "A", name))
    for c in cuts:
        f0, f1 = round(float(c[0]) * FPS), round((float(c[0]) + float(c[1])) * FPS)
        if f0 <= f < f1:
            out = join(c, a, load(os.path.join(work, "B", name)), (f - f0 + 1) / (f1 - f0 + 1))
            h = load(os.path.join(work, "H", name), cv2.IMREAD_UNCHANGED).astype(np.float32)
            al = h[..., 3:4] / 255
            return (out * (1 - al) + h[..., :3] * al + .5).astype(np.uint8)
    return a


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("work"); ap.add_argument("out")
    ap.add_argument("--size", default="1080x1920"); ap.add_argument("--seconds", type=float, required=True)
    ap.add_argument("--start", type=float, default=0, help="film time of the first exported frame; cut times stay in film time")
    ap.add_argument("--cut", action="append", default=[]); ap.add_argument("--crf", type=int, default=15)
    o = ap.parse_args()
    cuts = [c.split(":") for c in o.cut]
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", o.size, "-r", str(FPS), "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "slow", "-crf", str(o.crf),
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart", o.out],
        stdin=subprocess.PIPE)
    first = round(o.start * FPS)
    for f in range(first, first + round(o.seconds * FPS)):
        enc.stdin.write(frame(o.work, f, cuts).tobytes())
    enc.stdin.close()
    sys.exit(enc.wait())
