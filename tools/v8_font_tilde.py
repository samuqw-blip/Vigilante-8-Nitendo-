#!/usr/bin/env python3
"""vigilante8-nx (2026-12-19): ã õ Ã Õ for the PT-BR translation, drawn into the game's two font atlases.

The fonts (8-bit atlases with a soft outline, found with dump_textures) have ä ö Ä Ö and ñ Ñ but no ã õ Ã Õ. Portuguese
needs no umlaut, so each umlaut glyph is redrawn with a tilde: its dots erased and the tilde of ñ (Ñ for capitals) put
over its letter. tools/v8_text.py writes ã as ä (and so on) and the replaced atlas shows ä as ã.

  python -I tools/v8_font_tilde.py DUMP_DIR PACK_DIR      (DUMP_DIR: app/out/pc/textures/dump of a run with
                                                          --dump_textures=true; PACK_DIR: a replacement pack, outside Git)
Run the game with --replace_textures=true --texture_packs=PACK_DIR. The atlases are the game's: never in Git.
"""
import glob
import os
import sys

# atlas hash prefix: [(glyph band y0, y1, x0, x1) of the umlaut letter, (band and x of the tilde source)]
# Found by the bands and columns of non-black pixels in each atlas (one glyph per run of columns).
ATLASES = {
    '1fa49aea': [  # the title / menu font, 288x352
        ((280, 314, 227, 249), (319, 344, 103, 125)),  # ä <- ñ
        ((319, 344, 185, 205), (319, 344, 103, 125)),  # ö <- ñ
        ((245, 279, 127, 150), (280, 314, 0, 23)),     # Ä <- Ñ
        ((280, 314, 46, 69), (280, 314, 0, 23)),       # Ö <- Ñ
    ],
    '21424d2f': [  # the small text font, 112x672
        ((563, 592, 78, 94), (598, 621, 77, 93)),      # ä <- ñ
        ((631, 654, 32, 48), (598, 621, 77, 93)),      # ö <- ñ
        ((495, 527, 32, 48), (528, 556, 21, 38)),      # Ä <- Ñ
        ((528, 556, 56, 74), (528, 556, 21, 38)),      # Ö <- Ñ
    ],
}
HEADER = 128


def split_row(px, w, glyph):
    """The row between the accent and the letter: the least bright row in the glyph's upper half."""
    y0, y1, x0, x1 = glyph
    rows = [max(px[y * w + x] for x in range(x0, x1)) for y in range(y0, y1)]
    top = next(i for i, r in enumerate(rows) if r > 8)
    upper = range(top + 3, top + (y1 - y0 - top) * 2 // 3)
    i = min(upper, key=lambda k: (rows[k], -k))
    return y0 + top, y0 + i


def redraw(px, w, target, source):
    """Erase the umlaut dots and draw a tilde in their place, with the dots' own glow: a bright core fading out over
    the dots' radius (the fonts are soft, so a drawn stroke with that profile matches them better than a copied
    tilde, which the soft outline joins to its letter)."""
    del source  # the ñ / Ñ tilde, cut out, looked broken (it merges with its letter); kept in the table as the model
    y0, y1, tx0, tx1 = target
    top, split = split_row(px, w, target)
    zone = [(x, y) for y in range(top, split) for x in range(tx0, tx1) if px[y * w + x] > 8]
    xl = min(x for x, _ in zone)
    xr = max(x for x, _ in zone)
    peak = max(px[y * w + x] for x, y in zone)
    radius = (xr - xl + 1) / 4 + 0.5          # one dot is half the zone wide
    # free rows above the dots (black across the glyph) give the wave room
    extra = 0
    while extra < 3 and top - extra - 1 >= 0 and all(px[(top - extra - 1) * w + x] == 0 for x in range(tx0, tx1)):
        extra += 1
    for y in range(top, split):
        for x in range(tx0, tx1):
            px[y * w + x] = 0
    first, last = top - min(extra, 1), split - 1
    stroke = radius * 0.8                     # a little thinner than a dot: a tilde is a line, not two blobs
    ym = (first + last) / 2
    amp = 1.2 if radius > 3 else 0.9          # the fonts' own ñ tilde is wide and flat
    a, b = xl + stroke * 0.5 - 1, xr - stroke * 0.5 + 1
    import math
    pts = [(a + (b - a) * i / 120, ym - amp * math.sin(2 * math.pi * i / 120)) for i in range(121)]
    radius = stroke
    for y in range(first - 1, split + 1):
        for x in range(tx0, tx1):
            d = min(math.hypot(x - px_, y - py_) for px_, py_ in pts)
            if d < radius:
                v = int(peak * (1 - (d / radius) ** 1.5))
                if y < split:
                    px[y * w + x] = max(px[y * w + x], v)
                else:
                    px[y * w + x] = max(px[y * w + x], v // 2)


def main():
    dump, pack = sys.argv[1], sys.argv[2]
    os.makedirs(pack, exist_ok=True)
    for prefix, jobs in ATLASES.items():
        files = glob.glob(os.path.join(dump, prefix + '*.dds'))
        if not files:
            sys.exit(f'{prefix}: no dump (run with --dump_textures=true past the menus)')
        data = bytearray(open(files[0], 'rb').read())
        h = int.from_bytes(data[12:16], 'little')
        w = int.from_bytes(data[16:20], 'little')
        px = data[HEADER:HEADER + w * h]
        for target, source in jobs:
            redraw(px, w, target, source)
        data[HEADER:HEADER + w * h] = px
        out = os.path.join(pack, os.path.basename(files[0]))
        open(out, 'wb').write(data)
        print(f'{os.path.basename(files[0])}: {len(jobs)} glyphs with a tilde -> {out}')


if __name__ == '__main__':
    main()
