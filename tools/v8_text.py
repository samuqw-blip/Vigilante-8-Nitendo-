#!/usr/bin/env python3
"""vigilante8-nx (2026-12-19): the game's text files (data/Text_<LANG>.ibz) out and back in, for the PT-BR translation.

Format (pesquisa/traducao-formato-texto.md): 4-byte little-endian size + zlib -> an 'ISOP' block; at 0x28 the count of a
relocation table (u32 offsets of the in-file pointers) that follows at 0x2C. A text is a record {u32 0x41, u32 pointer}
whose pointer is relocated and names a Latin-1 string ending in 0; two records are lists {u32 0x41, pointer, u32 count, pointers}
(its entries are not in the relocation table; they are listed here by their own location).

  dump  IBZ OUT.tsv          one line per string pointer: LOCATION<TAB>text (newline as \\n, control bytes as \\xNN)
  build IBZ TRANS.tsv OUT [--til | --sem-fonte]
                             TRANS: LOCATION<spaces or tab>new text, or LOCATION @old@new (a part replaced: the credits
                             keep their names); each new text is appended at the block's end and its pointer moved there
                             (the old string stays, unused), so nothing else moves. The game's font has no ã/õ: by default
                             they are written as ä/ö (Ä/Ö), whose glyphs tools/v8_font_tilde.py redraws with a tilde
                             (play with that texture pack); --sem-fonte writes a/o instead (no pack), --til writes them as is.

The game's text never goes into Git: dump writes to a folder outside it; TRANS holds only our own text.
"""
import re
import struct
import sys
import zlib


def load(path):
    d = open(path, 'rb').read()
    b = zlib.decompress(d[4:])
    assert b[:4] == b'ISOP' and struct.unpack_from('<I', d, 0)[0] == len(b)
    n = struct.unpack_from('<I', b, 0x28)[0]
    return bytearray(b), list(struct.unpack_from('<%dI' % n, b, 0x2C))


def u32(b, o):
    return struct.unpack_from('<I', b, o)[0]


def cstr(b, p):
    return b[p:b.index(0, p)].decode('latin-1')


def strings(b, rel):
    """(pointer location, text) for each string, in file order."""
    first = 0x2C + 4 * len(rel)
    for r in rel:
        p = u32(b, r)
        n = u32(b, r + 4)
        if p == r + 8 and 0 < n < 64 and all(first <= u32(b, p + 4 * i) < len(b) for i in range(n)):
            for i in range(n):  # a list: {u32 0x41, u32 pointer to the entries, u32 count, entries}
                q = p + 4 * i
                yield q, cstr(b, u32(b, q))
            continue
        yield r, cstr(b, p)


def esc(s):
    """Control and markup bytes (colour, icon and layout codes: 0x01-0x1F, 0x7F-0xA0) as \\xNN, so a line can be edited."""
    out = []
    for ch in s.replace('\\', '\\\\'):
        o = ord(ch)
        if ch == '\n':
            out.append('\\n')
        elif o < 0x20 or 0x7F <= o <= 0xA0:
            out.append('\\x%02X' % o)
        else:
            out.append(ch)
    return ''.join(out)


def unesc(s):
    return re.sub(r'\\(x[0-9A-Fa-f]{2}|n|\\)',
                  lambda m: '\n' if m.group(1) == 'n' else '\\' if m.group(1) == '\\' else chr(int(m.group(1)[1:], 16)), s)


def main():
    cmd = sys.argv[1]
    b, rel = load(sys.argv[2])
    if cmd == 'dump':
        with open(sys.argv[3], 'w', encoding='utf-8', newline='\n') as f:
            for r, s in strings(b, rel):
                f.write(f'{r:05X}\t{esc(s)}\n')
        return
    assert cmd == 'build'
    known = dict(strings(b, rel))
    new = {}
    for n, line in enumerate(open(sys.argv[3], encoding='utf-8'), 1):
        line = line.rstrip('\n')
        if not line.strip() or line.startswith('#'):
            continue
        m = re.match(r'([0-9A-Fa-f]{5})\s+(.*)$', line)
        if not m or int(m.group(1), 16) not in known:
            sys.exit(f'{sys.argv[3]}:{n}: not LOCATION text, or LOCATION is not a string pointer in this file')
        r, text = int(m.group(1), 16), unesc(m.group(2))
        if text.startswith('@'):  # @old@new: a part of the original (or of the text so far) replaced
            _, old, rep = text.split('@', 2)
            cur = new.get(r, known[r])
            if old not in cur:
                sys.exit(f'{sys.argv[3]}:{n}: {old!r} not found')
            new[r] = cur.replace(old, rep)
        else:
            new[r] = text
    if '--til' in sys.argv:
        tilde = {}
    elif '--sem-fonte' in sys.argv:
        tilde = str.maketrans('ãõÃÕ', 'aoAO')
    else:
        tilde = str.maketrans('ãõÃÕ', 'äöÄÖ')  # drawn as ã/õ by the v8_font_tilde.py pack
    done = 0
    for r, text in new.items():
        while len(b) % 4:
            b.append(0)
        struct.pack_into('<I', b, r, len(b))
        b += text.translate(tilde).encode('latin-1') + b'\0'
        done += 1
    while len(b) % 4:
        b.append(0)
    struct.pack_into('<I', b, 8, len(b))  # the block's own size
    open(sys.argv[4], 'wb').write(struct.pack('<I', len(b)) + zlib.compress(bytes(b), 9))
    print(f'{done} texts replaced, block {len(b)} bytes -> {sys.argv[4]}')


if __name__ == '__main__':
    main()
