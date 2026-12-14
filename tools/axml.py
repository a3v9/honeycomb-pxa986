#!/usr/bin/env python3
"""Minimal Android binary XML (AXML) -> text dumper.  usage: axml.py <file.apk|AndroidManifest.xml> [entry]"""
import struct, sys, zipfile


def strings(d, off):
    _, hsz, csz, n, _sn, flags, so, _sso = struct.unpack_from('<HHIIIIII', d, off)
    utf8 = flags & 0x100
    offs = struct.unpack_from('<%dI' % n, d, off + hsz)
    out = []
    for o in offs:
        p = off + so + o
        if utf8:
            l = d[p]; p += 2 if l & 0x80 else 1
            l = d[p];
            if l & 0x80: l = ((l & 0x7f) << 8) | d[p + 1]; p += 2
            else: p += 1
            out.append(d[p:p + l].decode('utf-8', 'replace'))
        else:
            l = struct.unpack_from('<H', d, p)[0]; p += 2
            if l & 0x8000: l = ((l & 0x7fff) << 16) | struct.unpack_from('<H', d, p)[0]; p += 2
            out.append(d[p:p + 2 * l].decode('utf-16le', 'replace'))
    return out


def dump(d):
    off = 8; pool = []; depth = 0; lines = []
    while off < len(d):
        t, hsz, csz = struct.unpack_from('<HHI', d, off)
        if t == 0x0001:
            pool = strings(d, off)
        elif t == 0x0102:
            ns, name, ao, asz, ac = struct.unpack_from('<iiHHH', d, off + 16)
            attrs = []
            for i in range(ac):
                a = off + 16 + ao + i * asz
                ans, an, araw, _s, _z, dt, dv = struct.unpack_from('<iiiHBBI', d, a)
                if araw >= 0: v = pool[araw]
                elif dt == 0x10: v = str(struct.unpack('<i', struct.pack('<I', dv))[0])
                elif dt == 0x12: v = 'true' if dv else 'false'
                elif dt == 0x01: v = '@0x%08x' % dv
                else: v = '0x%x' % dv
                attrs.append('%s="%s"' % (pool[an] if an >= 0 else '?', v))
            lines.append('  ' * depth + '<%s %s>' % (pool[name], ' '.join(attrs)))
            depth += 1
        elif t == 0x0103:
            depth -= 1
        off += csz
    return '\n'.join(lines)


if __name__ == '__main__':
    f = sys.argv[1]
    if f.endswith(('.apk', '.jar')):
        d = zipfile.ZipFile(f).read(sys.argv[2] if len(sys.argv) > 2 else 'AndroidManifest.xml')
    else:
        d = open(f, 'rb').read()
    print(dump(d))
