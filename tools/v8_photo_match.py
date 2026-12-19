"""Fit a photo texture (ambientCG, CC0) to one of the game's: resize to the original's shape times a factor and
match each colour channel's mean and spread to the original's, so the photo keeps the game's palette and brightness.
  python -I tools/v8_photo_match.py ORIGINAL.png PHOTO.jpg OUT.png [--fator=2] [--forca=1.0]
--forca blends the matched photo with the original's colours scaled up (1: all photo)."""
import sys
import numpy as np
from PIL import Image


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    opts = dict(a[2:].split('=', 1) for a in sys.argv[1:] if a.startswith('--'))
    fator, forca = int(opts.get('fator', 2)), float(opts.get('forca', 1.0))
    orig = Image.open(args[0]).convert('RGBA')
    w, h = orig.size[0] * fator, orig.size[1] * fator
    photo = Image.open(args[1]).convert('RGB')
    side = min(photo.size)  # a square photo cut to the original's aspect, then scaled
    pw, ph = (side, side * h // w) if w >= h else (side * w // h, side)
    photo = photo.crop((0, 0, pw, ph)).resize((w, h), Image.LANCZOS)
    o = np.asarray(orig.convert('RGB'), np.float32)
    p = np.asarray(photo, np.float32)
    for c in range(3):
        p[..., c] = (p[..., c] - p[..., c].mean()) / (p[..., c].std() + 1e-6) * o[..., c].std() + o[..., c].mean()
    big = np.asarray(orig.convert('RGB').resize((w, h), Image.LANCZOS), np.float32)
    out = np.clip(p * forca + big * (1 - forca), 0, 255).astype(np.uint8)
    res = Image.fromarray(out, 'RGB').convert('RGBA')
    res.putalpha(orig.getchannel('A').resize((w, h), Image.LANCZOS))
    res.save(args[2])


if __name__ == '__main__':
    main()
