"""Prepare the generated stills for film.html: light-off versions and soft backgrounds.

    python photos.py <stills-dir>
"""
import os, sys
import numpy as np
from PIL import Image, ImageFilter

src, out = sys.argv[1], os.path.join(os.path.dirname(os.path.abspath(__file__)), "photos")
os.makedirs(out, exist_ok=True)


def save(im, name):
    im.convert("RGB").save(os.path.join(out, name), quality=93, subsampling=0)


def off(im, cx, cy, r):
    """Take the warm light out of the area around a lamp."""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    y, x = np.mgrid[:h, :w]
    m = np.clip(1.6 - np.hypot(x - cx, y - cy) / r, 0, 1)[..., None]
    b = np.minimum(a[..., 2:3], 46 + .12 * a[..., 2:3])
    warm = np.clip((a[..., 0:1] - a[..., 2:3]) / 40, 0, 1)
    warm = np.maximum(warm, np.clip(1.5 - np.hypot(x - cx, y - cy) / (r * .09), 0, 1)[..., None])   # the white-hot core too
    return Image.fromarray((a + (b * np.array([.92, .98, 1.12]) - a) * m * warm).clip(0, 255).astype(np.uint8))


phone = Image.open(os.path.join(src, "1-phone.png")).convert("RGB")
box = (985, 1706, 1100, 1752)                                       # unreadable maker's mark
phone.paste(phone.crop(box).filter(ImageFilter.GaussianBlur(9)), box)
save(phone, "phone-on.jpg")
save(off(phone, 916, 1768, 620), "phone-off.jpg")
shop = Image.open(os.path.join(src, "2-shop.png")).convert("RGB")
shop = shop.point(lambda c: 255 * (c / 255) ** .84)                   # lift the dusk a little for phones
save(shop, "shop-on.jpg")
save(off(shop, 492, 1730, 110), "shop-off.jpg")
for n, name in (("3-caller", "caller"), ("5-morning", "morning")):
    im = Image.open(os.path.join(src, n + ".png")).convert("RGB")
    save(im, name + ".jpg")
    save(im.resize((540, 956)).filter(ImageFilter.GaussianBlur(13)), name + "-soft.jpg")
