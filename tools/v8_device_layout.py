#!/usr/bin/env python3
"""vigilante8-nx (2026-12-19): the renderer's device layout and data addresses moved from Beautiful Katamari's
(XDK 2.0.5632) to Vigilante 8: Arcade's (XDK 2.0.7645), in app/src/renut_engine.

Every value Katamari changed carries a note `katamari-nx: A->B` (A = banjo-nx's, N&B title update 3, XDK 2.0.7978;
B = Katamari's). XDK 2.0.7645 is N&B's base game XDK, and d3d.h states the rule between the two: "TU3's CDevice grew by
4 bytes from 0x2AC0 and by 8 from 0x2E30; the fields from 0x3390 on are where they were" (7645 offsets). So a 7645
offset is A - 4 for A in [0x2AC4, 0x2E38), A - 8 for A in [0x2E38, 0x3390), else A. Checked three ways (2026-12-19):
121 of the 163 notes' values are displacements in this game's own Direct3D code; keflings-nx (XDK 2.0.7645) writes the
same values in its device set-up (0x2FA0, 0x3090, 0x2FD8, 0x2E2C, ...); and the game's SetIndices reads 0x3094.

Data addresses (A or B >= 0x82000000) are this game's own, each found in its code (see DATA below).
A note on a comment line only (no value on the line) is listed for a look by hand.

  python -I tools/v8_device_layout.py [--check]
"""
import argparse
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'app', 'src', 'renut_engine')
NOTE = re.compile(r'katamari-nx: ((?:(?:0x[0-9A-Fa-f]+|\d+) ?-> ?(?:0x[0-9A-Fa-f]+|\d+)(?:, )?)+)')
PAIR = re.compile(r'(0x[0-9A-Fa-f]+|\d+) ?-> ?(0x[0-9A-Fa-f]+|\d+)')

# Katamari's data address -> (this game's, evidence)
DATA = {
    0x82AD8E48: (0x823915C0, 'render state table: 101 records {getter, setter, default}, 80 pairs named by the hook map'),
    0x82AD9308: (0x82391A80, 'sampler state table: 20 records right after the render table, as in Katamari (+0x4C0)'),
    0x820FA9D0: (0x82008750, 'GPU format table: formed by GetSubresourceLayout / GetLevelLayout; 64 u16 (DXT1 4 bpp, DXT2-5 8, 8888 32)'),
    0x82AD93F8: (0x82391B78, 'global qword: 82145EA0 (CreateDevice calls it) copies it to the device at +10880'),
    0x820FAEB4: (0x820087D0, 'D3DVIEWPORT9 {0, 0, 0xFFFF, 0xFFFF, 0.0, 1.0}: the only copy in the image, after the format table'),
    0x8315DFE0: (0x824AF494, 'XPhysicalAlloc 82324AF8: lwz of 0x824AF494, when set clears 0x20000000 (MEM_LARGE_PAGES)'),
    0x8315E830: (0x82483B70, 'HiZ owner: the only global both CreateSurface (82138D68) and D3DResource_Destroy (82135E38) use'),
}


def v7645(a):
    if 0x2AC4 <= a < 0x2E38:
        return a - 4
    if 0x2E38 <= a < 0x3390:
        return a - 8
    return a


def fmt_like(tok, v):
    return ('0x%X' % v) if tok.lower().startswith('0x') else str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    done, by_hand, unchanged = [], [], []
    for path in sorted(glob.glob(os.path.join(SRC, '**', '*.*'), recursive=True)):
        if not path.endswith(('.cpp', '.h')):
            continue
        raw = open(path, 'rb').read().decode('utf-8')
        eol = '\r\n' if '\r\n' in raw else '\n'
        lines = raw.split(eol)
        changed = False
        for i, line in enumerate(lines):
            m = NOTE.search(line)
            if not m or 'vigilante8-nx: 2.0.7645' in line:
                continue
            code, sep, comment = line.partition('//')
            notes = []
            for pa, pb in PAIR.findall(m.group(1)):
                A, Bv = int(pa, 0), int(pb, 0)
                if A >= 0x82000000 or Bv >= 0x82000000:
                    if Bv not in DATA:
                        by_hand.append('%s:%d data %s->%s not in DATA' % (os.path.relpath(path, SRC), i + 1, pa, pb))
                        continue
                    new, ev = DATA[Bv]
                else:
                    new, ev = v7645(A), None
                toks = [t for t in re.findall(r'\b0x[0-9A-Fa-f]+\b|\b\d+\b', code) if int(t, 0) == Bv]
                if not toks:
                    by_hand.append('%s:%d %s->%s: no value on the line (%s)' % (
                        os.path.relpath(path, SRC), i + 1, pa, pb, line.strip()[:90]))
                    continue
                if new == Bv:
                    unchanged.append('%s:%d %s' % (os.path.relpath(path, SRC), i + 1, pb))
                    continue
                code = re.sub(r'\b%s\b' % re.escape(toks[0]), fmt_like(toks[0], new), code, count=1)
                notes.append(fmt_like(toks[0], new) + ((' (' + ev + ')') if ev else ''))
            if notes:
                lines[i] = code + sep + comment + '; vigilante8-nx: 2.0.7645 ' + ', '.join(notes)
                done.append('%s:%d %s' % (os.path.relpath(path, SRC), i + 1, ', '.join(n[:40] for n in notes)))
                changed = True
        if changed and not a.check:
            open(path, 'wb').write(eol.join(lines).encode('utf-8'))
    out = os.path.join(ROOT, 'out', 'renut_map', 'device_layout_report.txt')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(['changed ' + d for d in done] + ['by hand ' + b for b in by_hand] +
                          ['same    ' + u for u in unchanged]) + '\n')
    print('%d lines changed, %d to do by hand, %d already right -> %s' % (len(done), len(by_hand), len(unchanged), out))


if __name__ == '__main__':
    main()
