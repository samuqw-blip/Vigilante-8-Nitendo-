#!/usr/bin/env python3
"""vigilante8-nx (2026-12-19): a texture replacement pack from upscaled images (Real-ESRGAN, photos...).

  python -I tools/v8_tex_pack.py DUMP_DIR IMAGES_DIR PACK_DIR [--fator=N] [HASH ...]

DUMP_DIR: the .dds files of a run with --dump_textures=true (their names are the hashes the game looks up).
IMAGES_DIR: <hash>.png, the new image of each (any size; at most 4096 on a side is kept). PACK_DIR: the pack written
(outside Git: it is the game's art, redrawn). With HASHes, only those; without, every image that has a dump.

--fator=N (default 2): the new size is the original's times N at most. A replacement lives in the game's own
(guest, 512 MiB) physical memory next to the original: a whole 4x pack (285 MiB for the oil fields) did not fit, the
last third failed to allocate.

Each replacement keeps its original's format (replace_textures requires it) -- DXT1, DXT5 or 8-bit grey -- with
a full mip chain. Left out: two-channel normal maps (ATI2, an upscaler's colour model breaks them) and the two fonts
(tools/v8_font_tilde.py's pack). Play with --texture_packs="<font pack>;PACK_DIR" (a later pack wins a clash).
"""
import io
import os
import sys

from PIL import Image

SKIP = {'1fa49aea8331ab30', '21424d2fa4cb4dc7'}   # the fonts: their own pack (ã/õ)
MAX_SIDE = 4096
MAX_MIPS = 13


def kind(header):
    cc = header[84:88]
    if cc in (b'DXT1', b'DXT5'):
        return cc.decode()
    if cc == b'\0\0\0\0' and int.from_bytes(header[88:92], 'little') == 8:
        return 'L8'
    return None


def resize(img, size):
    """Pillow resizes RGBA premultiplied: the colour under alpha 0 comes out black, which a texture whose alpha is a
    mask (normal maps' height, snow blends) shows. Colour and alpha apart."""
    if img.mode != 'RGBA':
        return img.resize(size, Image.LANCZOS)
    out = img.convert('RGB').resize(size, Image.LANCZOS)
    out.putalpha(img.getchannel('A').resize(size, Image.LANCZOS))
    return out


def encode(img, k):
    if k == 'L8':
        return img.convert('L').tobytes()
    b = io.BytesIO()
    img = img.convert('RGBA')
    if k == 'DXT1':
        # DXT1's alpha is one bit (punch-through); Pillow's encoder keeps far more than half-covered pixels, and an
        # upscaler's soft edges then came out as dark opaque blots around foliage. Cut at half, as the format does.
        img.putalpha(img.getchannel('A').point(lambda v: 255 if v >= 128 else 0))
    img.save(b, 'DDS', pixel_format=k)
    return b.getvalue()[128:]


def build(dump, images, pack, hashes, factor=2):
    os.makedirs(pack, exist_ok=True)
    done, skipped = 0, []
    for h in hashes:
        src = os.path.join(dump, h + '.dds')
        png = os.path.join(images, h + '.png')
        if h in SKIP or not os.path.exists(src) or not os.path.exists(png):
            skipped.append((h, 'font' if h in SKIP else 'no dump/image'))
            continue
        header = bytearray(open(src, 'rb').read(128))
        k = kind(header)
        if not k:
            skipped.append((h, 'format ' + repr(bytes(header[84:88]))))
            continue
        img = Image.open(png)
        img = img.convert('RGBA' if k == 'DXT5' or (k == 'DXT1' and 'A' in img.mode) else
                          'L' if k == 'L8' else 'RGB')
        w, h_ = img.size
        ow = int.from_bytes(header[16:20], 'little')
        scale = min(1.0, MAX_SIDE / max(w, h_), ow * factor / w)
        if scale < 1:
            img = resize(img, (int(w * scale), int(h_ * scale)))
            w, h_ = img.size
        w, h_ = max(4, w // 4 * 4), max(4, h_ // 4 * 4)   # whole 4x4 blocks
        img = resize(img, (w, h_)) if img.size != (w, h_) else img
        data, lw, lh, mips = [], w, h_, 0
        while mips < MAX_MIPS:
            level = img if (lw, lh) == (w, h_) else resize(img, (lw, lh))
            data.append(encode(level, k))
            mips += 1
            if lw == 1 and lh == 1:
                break
            lw, lh = max(1, lw // 2), max(1, lh // 2)
        header[12:16] = h_.to_bytes(4, 'little')
        header[16:20] = w.to_bytes(4, 'little')
        header[20:24] = (len(data[0]) if k != 'L8' else w).to_bytes(4, 'little')
        header[28:32] = mips.to_bytes(4, 'little')
        header[8:12] = (int.from_bytes(header[8:12], 'little') | 0x20000).to_bytes(4, 'little')  # DDSD_MIPMAPCOUNT
        header[108:112] = (int.from_bytes(header[108:112], 'little') | 0x400008).to_bytes(4, 'little')  # complex|mipmap
        with open(os.path.join(pack, h + '.dds'), 'wb') as f:
            f.write(header)
            for d in data:
                f.write(d)
        done += 1
    print(f'{done} textures -> {pack}')
    for h, why in skipped:
        print(f'  skipped {h}: {why}')


def main():
    dump, images, pack = sys.argv[1:4]
    opts = [a for a in sys.argv[4:] if a.startswith('--fator=')]
    factor = float(opts[-1].split('=')[1]) if opts else 2
    hashes = [a for a in sys.argv[4:] if not a.startswith('--')] or sorted(f[:-4] for f in os.listdir(images) if f.endswith('.png'))
    build(dump, images, pack, hashes, factor)


if __name__ == '__main__':
    main()
