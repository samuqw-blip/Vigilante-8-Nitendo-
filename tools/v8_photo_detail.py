"""Add a photo's fine grain (ambientCG, CC0) to an upscaled game texture, keeping the texture's own design and colours:
the photo's luminance minus its blur (the detail only) added to each channel of the upscaled image.
  python -I tools/v8_photo_detail.py UPSCALED.png PHOTO.jpg OUT.png [--forca=0.6] [--raio=3] [--repete=2]
--repete tiles the photo that many times across the texture (smaller grain); --raio is the blur radius in pixels
(the coarsest detail kept)."""
import sys
import numpy as np
from PIL import Image, ImageFilter


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    opts = dict(a[2:].split('=', 1) for a in sys.argv[1:] if a.startswith('--'))
    forca, raio, rep = float(opts.get('forca', 0.6)), float(opts.get('raio', 3)), int(opts.get('repete', 2))
    up = Image.open(args[0]).convert('RGBA')
    w, h = up.size
    photo = Image.open(args[1]).convert('L')
    tw, th = max(1, w // rep), max(1, h // rep)
    tile = photo.resize((tw, th), Image.LANCZOS)
    full = Image.new('L', (w, h))
    for y in range(0, h, th):
        for x in range(0, w, tw):
            full.paste(tile, (x, y))
    p = np.asarray(full, np.float32)
    detail = p - np.asarray(full.filter(ImageFilter.GaussianBlur(raio)), np.float32)
    detail /= detail.std() + 1e-6
    rgb = np.asarray(up.convert('RGB'), np.float32)
    lum = rgb.mean(axis=2, keepdims=True)
    amp = forca * 0.12 * np.maximum(lum, 24.0)  # grain proportional to brightness (dark stays dark)
    out = np.clip(rgb + detail[..., None] * amp, 0, 255).astype(np.uint8)
    res = Image.fromarray(out, 'RGB').convert('RGBA')
    res.putalpha(up.getchannel('A'))
    res.save(args[2])


if __name__ == '__main__':
    main()
