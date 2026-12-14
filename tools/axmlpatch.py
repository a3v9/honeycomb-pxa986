#!/usr/bin/env python3
"""In-place attribute edits in Android binary XML (AXML): same size, no chunk rewrite.

set_dim0(xml_bytes, view_id, attrs) -> bytes
    For the element whose android:id == view_id, set each named attribute (which must
    already exist on it) to the dimension 0px.
"""
import struct

TYPE_REFERENCE, TYPE_DIMENSION = 0x01, 0x05


def _pool(d, off):
    _t, hsz, _csz, n, _sn, flags, so, _sso = struct.unpack_from('<HHIIIIII', d, off)
    offs = struct.unpack_from('<%dI' % n, d, off + hsz)
    out = []
    for o in offs:
        p = off + so + o
        if flags & 0x100:
            l = d[p]; p += 2 if l & 0x80 else 1
            l = d[p]
            if l & 0x80: l = ((l & 0x7f) << 8) | d[p + 1]; p += 2
            else: p += 1
            out.append(d[p:p + l].decode('utf-8', 'replace'))
        else:
            l = struct.unpack_from('<H', d, p)[0]; p += 2
            if l & 0x8000: l = ((l & 0x7fff) << 16) | struct.unpack_from('<H', d, p)[0]; p += 2
            out.append(d[p:p + 2 * l].decode('utf-16le', 'replace'))
    return out


def set_dim0(data, view_id, attrs):
    d = bytearray(data)
    off, pool, hits = 8, [], 0
    while off < len(d):
        t, hsz, csz = struct.unpack_from('<HHI', d, off)
        if t == 0x0001:
            pool = _pool(bytes(d), off)
        elif t == 0x0102:
            ao, asz, ac = struct.unpack_from('<HHH', d, off + 24)
            base = off + 16 + ao
            found = {}
            for i in range(ac):
                a = base + i * asz
                _ns, an, _raw, _s, _z, dt, dv = struct.unpack_from('<iiiHBBI', d, a)
                found[pool[an]] = (a, dt, dv)
            if 'id' in found and found['id'][1] == TYPE_REFERENCE and found['id'][2] == view_id:
                for name in attrs:
                    a = found[name][0]          # KeyError = attribute missing: refuse
                    struct.pack_into('<iHBBI', d, a + 8, -1, 8, 0, TYPE_DIMENSION, 0)
                hits += 1
        off += csz
    assert hits == 1, (hex(view_id), hits)
    return bytes(d)
