#!/usr/bin/env python3
"""vigilante8-nx (2026-12-19): place Renut's Direct3D hooks in Vigilante 8: Arcade (XDK 2.0.7645, D3D9 2.0.7645).

A Kingdom for Keflings (keflings-nx, public) links the same Direct3D library (2.0.7645.1) and its hooks are already at
its own addresses, each named by the D3D function in its trailing comment. The linker keeps the library's function
order but drops the functions a game does not reference, so a Keflings address maps to ours by a delta that is constant
along a run of functions and shifts a little between runs.

Anchors: the leads of tools/xdk_sigmatch.py find (the 2.0.6534, 2.0.6274 and 2.0.5632 tables) that name exactly one
address in this game. For every Keflings hook the candidates are its address plus the delta of the nearest anchor
below and of the nearest anchor above (in Keflings order). A candidate is accepted when:
  - it is a function start in this game's generated code (DEFINE_REX_FUNC), and
  - its instruction count equals the count any of the three tables gives that D3D name (the XDKs agree on nearly every
    function's size), or the name is in no table and both neighbouring anchors give the same delta.
Everything else is listed for a look by hand. Nothing is written into the hooks here.

  python -I tools/v8_hook_remap.py --kef <keflings-nx>/app/src/renut_engine/gpu/d3d/hooks --gen app/generated \
      --find out/renut_map/find_6534.txt out/renut_map/find_6274.txt out/renut_map/find_5632.txt \
      --tables tools/xdk_2.0.6534_renut_sigs.json tools/xdk_2.0.6274_renut_sigs.json tools/xdk_2.0.5632_renut_sigs.json \
      --out out/renut_map/v8_hook_map.txt
"""
import argparse
import bisect
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xdk_sigmatch import sizes  # noqa: E402

HOOK = re.compile(r'^\s*(BANJO_RENUT_HOOK\w*|REX_HOOK_RAW\w*)\(\s*sub_([0-9A-F]{8})\b[^/]*(?://\s*(\w+))?')
LEAD = re.compile(r'^(\w+)\s+([0-9A-F]{8})\s')


def kef_hooks(d):
    out = []  # (kef address, name or None, macro, file)
    for f in sorted(glob.glob(os.path.join(d, '*.cpp'))):
        for line in open(f, encoding='utf-8'):
            m = HOOK.match(line)
            if m:
                out.append((int(m.group(2), 16), m.group(3), m.group(1), os.path.basename(f)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kef', required=True)
    ap.add_argument('--gen', required=True)
    ap.add_argument('--find', nargs='+', required=True)
    ap.add_argument('--tables', nargs='+', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--emit-map', help='write tools/v8_hook_rewrite.py\'s map (tools/renut_hook_map_v8.txt)')
    ap.add_argument('--hand', help='tools/v8_hook_map_hand.txt: NAME ADDR evidence, placed by hand')
    ap.add_argument('--image', help='out/renut_image.bin, for --state-tables')
    ap.add_argument('--state-tables', nargs='*', default=[],
                    help='ADDR:COUNT of this game\'s render and sampler state tables (823915C0:101 82391A80:20)')
    a = ap.parse_args()

    ours = sizes(a.gen)  # {address: instruction count}
    leads = {}
    for p in a.find:
        for line in open(p):
            m = LEAD.match(line)
            if m:
                leads.setdefault(m.group(1), set()).add(int(m.group(2), 16))
    counts = {}
    for p in a.tables:
        for name, e in json.load(open(p)).items():
            if isinstance(e, dict) and 'instructions' in e:
                counts.setdefault(name, set()).add(int(e['instructions']))

    hooks = kef_hooks(a.kef)
    # Anchors: a named Keflings hook whose name has one lead here, that lead a function start with a table size.
    anchors = []
    for ka, name, _, _ in hooks:
        if name and len(leads.get(name, ())) == 1:
            oa = next(iter(leads[name]))
            if oa in ours and ours[oa] in counts.get(name, ()):
                anchors.append((ka, oa - ka))
    anchors = sorted(set(anchors))
    akeys = [k for k, _ in anchors]

    rows, ok, review = [], 0, 0
    seen = set()
    for ka, name, macro, fn in hooks:
        if (ka, name) in seen:
            continue
        seen.add((ka, name))
        i = bisect.bisect_left(akeys, ka)
        below = anchors[i - 1][1] if i > 0 else None
        above = anchors[i][1] if i < len(anchors) else None
        if i < len(anchors) and akeys[i] == ka:
            below = above = anchors[i][1]
        cands = [d for d in (below, above) if d is not None]
        want = counts.get(name or '', set())
        verdict, oa, why = 'REVIEW', None, ''
        for d in dict.fromkeys(cands):
            c = ka + d
            if c not in ours:
                continue
            if want and ours[c] in want:
                verdict, oa, why = 'OK', c, 'size %d = table' % ours[c]
                break
            if not want and below is not None and below == above:
                verdict, oa, why = 'OK', c, 'same delta both sides, no table size (%d insns)' % ours[c]
                break
        if verdict != 'OK' and want and 0 < i < len(anchors):
            # Second pass: the library keeps its order, so the function lies between the two anchors' addresses here.
            lo = akeys[i - 1] + anchors[i - 1][1]
            hi = akeys[i] + anchors[i][1]
            if akeys[i] == ka:
                lo = hi = ka + anchors[i][1]
            inside = [x for x in ours if lo < x < hi and ours[x] in want] if lo < hi else []
            if len(inside) == 1:
                verdict, oa, why = 'OK', inside[0], 'only function of size %d between anchors %08X..%08X' % (
                    ours[inside[0]], lo, hi)
        if verdict != 'OK' and want:
            # Third pass: the object files' runs come in another order here, and a run drops the functions this game
            # does not use. Try the deltas of the six nearest anchors (Keflings order), within +-0x800 bytes; accept a
            # single function start of the table's size.
            near = sorted(anchors, key=lambda t: abs(t[0] - ka))[:6]
            hits = set()
            for _, d in near:
                c0 = ka + d
                hits.update(x for x in ours if abs(x - c0) <= 0x800 and ours[x] in want)
            if len(hits) == 1:
                x = hits.pop()
                # Weak (a size can repeat near a run): PROBABLE, never bound without a look by hand.
                verdict, oa, why = 'PROBABLE', x, 'only function of size %d within 0x800 of a near anchor delta' % ours[x]
        if verdict == 'REVIEW':
            starts = ['%08X(%s)' % (ka + d, ours.get(ka + d, '-')) for d in dict.fromkeys(cands)]
            why = 'candidates %s, table sizes %s, leads %s' % (
                ' '.join(starts) or '-', sorted(want) or '-',
                ' '.join('%08X' % x for x in sorted(leads.get(name or '', ()))) or '-')
            review += 1
        elif verdict == 'OK':
            ok += 1
        else:
            review += 1
        rows.append('%-6s kef %08X -> %s  %-48s %-26s %-12s %s' % (
            verdict, ka, ('%08X' % oa) if oa else '--------', name or '(unnamed)', macro, fn, why))

    # Hand placements (tools/v8_hook_map_hand.txt, each with its evidence) win over every pass.
    if a.hand:
        hand = {}
        for line in open(a.hand, encoding='utf-8'):
            if line.strip() and not line.startswith('#'):
                n, addr, ev = line.split(None, 2)
                hand[n] = (None if addr == '-' else int(addr, 16), ev.strip())
        for j, r in enumerate(rows):
            p = r.split()
            if p[5] in hand:
                x, ev = hand[p[5]]
                if x is None:  # '-': unhooked by hand, whatever a pass found
                    if p[0] == 'OK':
                        ok -= 1
                        review += 1
                    rows[j] = 'REVIEW kef %s -> --------  %-48s %-26s %-12s hand: unhooked, %s' % (p[2], p[5], p[6], p[7], ev)
                    continue
                if p[0] != 'OK':
                    ok += 1
                    review -= 1
                rows[j] = 'OK     kef %s -> %08X  %-48s %-26s %-12s hand: %s' % (p[2], x, p[5], p[6], p[7], ev)

    # Last pass: the state tables (records {getter, setter, default}, 12 bytes). A record whose getter or setter was
    # placed names its partner: GetRenderState_X <-> SetRenderState_X, GetSamplerState_X <-> SetSamplerState_X.
    if a.image and a.state_tables:
        import struct
        img = open(a.image, 'rb').read()
        placed = {}
        for r in rows:
            p = r.split()
            if p[0] == 'OK':
                placed.setdefault(int(p[4], 16), set()).add(p[5])
        partner = {}
        for spec in a.state_tables:
            addr, n = spec.split(':')
            addr, n = int(addr, 16), int(n)
            for k in range(n):
                g, s, _ = struct.unpack_from('>III', img, addr - 0x82000000 + 12 * k)
                for x in placed.get(g, ()):
                    if '_Get' in x:
                        partner[x.replace('_Get', '_Set', 1)] = (s, '%08X record %d' % (addr, k))
                for x in placed.get(s, ()):
                    if '_Set' in x:
                        partner[x.replace('_Set', '_Get', 1)] = (g, '%08X record %d' % (addr, k))
        for j, r in enumerate(rows):
            p = r.split()
            if p[0] in ('REVIEW', 'PROBABLE') and p[5] in partner:
                x, why2 = partner[p[5]]
                if x in ours:
                    rows[j] = 'OK     kef %s -> %08X  %-48s %-26s %-12s %s' % (
                        p[2], x, p[5], p[6], p[7], 'state table ' + why2 + ' (its partner placed)')
                    ok += 1
                    review -= 1

    # Fourth pass, repeated while it places something: the nearest placed hooks before and after in Keflings order,
    # when their addresses here keep that order. With no function dropped between a neighbour and the hook, the
    # distance to that neighbour is the same in both games: a function start here at exactly that distance (from the
    # left or from the right) is the hook's place, when it is the only one.
    while True:
        placed_pairs = sorted((int(r.split()[2], 16), int(r.split()[4], 16)) for r in rows if r.startswith('OK'))
        pk = [k for k, _ in placed_pairs]
        taken = {o for _, o in placed_pairs}
        changed = False
        for j, r in enumerate(rows):
            p = r.split()
            if p[0] not in ('REVIEW', 'PROBABLE'):
                continue
            ka = int(p[2], 16)
            i = bisect.bisect_left(pk, ka)
            if i == 0 or i >= len(pk):
                continue
            (k0, o0), (k1, o1) = placed_pairs[i - 1], placed_pairs[i]
            if not (o0 < o1 and o1 - o0 <= k1 - k0 + 0x40):
                continue
            hits = {x for x in (o0 + (ka - k0), o1 - (k1 - ka)) if o0 < x < o1 and x in ours and x not in taken}
            # A start at the right distance can still be another function (a dropped one moved a neighbour): with a
            # table size, the size has to agree within 25 % (first runs: 4 of 14 hits failed this and were wrong).
            want_n = counts.get(p[5], set())
            if want_n:
                hits = {x for x in hits
                        if abs(ours[x] - min(want_n, key=lambda c: abs(c - ours[x]))) <= max(8, 0.25 * max(want_n))}
            if len(hits) == 1:
                x = hits.pop()
                rows[j] = 'OK     kef %s -> %08X  %-48s %-26s %-12s neighbour distance (%08X..%08X), %d insns' % (
                    p[2], x, p[5], p[6], p[7], o0, o1, ours[x])
                ok += 1
                review -= 1
                changed = True
                taken.add(x)
        if not changed:
            break

    # Collisions: two names at one address. The strongest evidence keeps it (an anchor's exact delta first); a tie at
    # the top sends every one of them back to be read by hand.
    rank = (('hand:', -1), ('size ', 0), ('same delta', 1), ('state table', 2), ('neighbour distance', 3), ('only function of size', 4))

    def strength(r):
        for key, v in rank:
            if key in r:
                return v
        return 9
    by_addr = {}
    for j, r in enumerate(rows):
        p = r.split()
        if p[0] == 'OK':
            by_addr.setdefault(p[4], []).append(j)
    for addr, js in by_addr.items():
        if len(js) < 2:
            continue
        js.sort(key=lambda j: strength(rows[j]))
        keep = [] if strength(rows[js[0]]) == strength(rows[js[1]]) else [js[0]]
        for j in js:
            if j not in keep:
                p = rows[j].split()
                rows[j] = 'REVIEW kef %s -> --------  %-48s %-26s %-12s collision at %s' % (p[2], p[5], p[6], p[7], addr)
                ok -= 1
                review += 1

    with open(a.out, 'w', encoding='utf-8') as f:
        f.write('# %d anchors; %d placed, %d to read by hand\n' % (len(anchors), ok, review))
        f.write('\n'.join(rows) + '\n')
    print('%d anchors, %d hooks: %d placed, %d to read by hand -> %s' % (len(anchors), len(rows), ok, review, a.out))
    if a.emit_map:
        emit_map(rows, a.hand, a.emit_map)


def emit_map(rows, hand_path, out_path):
    """tools/renut_hook_map_v8.txt, tools/v8_hook_rewrite.py's input: NAME ADDRESS|- evidence. BeginTiling / EndTiling bind
    the base's raw hooks (XDK 2.0.7645 keeps the full public forms, as 2.0.5632), so their names stay unhooked; the
    base's raw D3DResource_AddRef / _Release take those names' addresses; hand lines for names keflings-nx does not list
    are added as they are."""
    raw = {'D3DDevice_BeginTiling': '824EFBC8', 'D3DDevice_EndTiling': '824F0150'}
    out = ['# vigilante8-nx: Renut\'s Direct3D hooks at Vigilante 8: Arcade\'s functions (XDK 2.0.7645), read by',
           '# tools/v8_hook_rewrite.py. Written by tools/v8_hook_remap.py --emit-map: do not edit, edit the hand file.',
           '#   NAME  ADDRESS|-  evidence']
    seen, addr = set(), {}
    for r in rows:
        p = r.split()
        name = p[5]
        if name in seen:
            continue
        seen.add(name)
        ev = ' '.join(p[8:])[:160]
        if p[0] == 'OK':
            addr[name] = p[4]
        if name in raw:
            out.append('%-48s -         the N&B update form; raw:%s is bound instead' % (name, raw[name]))
            if p[0] == 'OK':
                out.append('%-48s %s  %s: %s' % ('raw:' + raw[name], p[4], name, ev))
        elif p[0] == 'OK':
            out.append('%-48s %s  %s' % (name, p[4], ev))
        else:
            out.append('%-48s -         not placed: %s' % (name, ev[:140]))
    for name, key in (('D3DResource_AddRef', '824DB550'), ('D3DResource_Release', '824DB5C8')):
        if name in addr:
            out.append('%-48s %s  %s (the base\'s raw form, A/B 717)' % ('raw:' + key, addr[name], name))
    if hand_path:
        for line in open(hand_path, encoding='utf-8'):
            if line.strip() and not line.startswith('#'):
                n, ad, ev = line.split(None, 2)
                if n not in seen:
                    out.append('%-48s %-8s  hand: %s' % (n, ad, ev.strip()))
    open(out_path, 'w', encoding='utf-8').write('\n'.join(out) + '\n')


if __name__ == '__main__':
    main()
