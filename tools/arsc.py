#!/usr/bin/env python3
"""Tiny resources.arsc reader/patcher for bag (array) entries.

  arsc.py dump <resources.arsc> <type> <name>      print every config's items of that bag
  arsc.py drop <in.arsc> <out.arsc> <type> <name> <value>...
        remove items whose string value is one of <value>s from that bag (all configs),
        in place: remaining items are moved up, count reduced, re-indexed. File size and
        every offset stay the same (the freed bytes become unused slack in the entry).
"""
import struct, sys


def pool(d, off):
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


def bags(d, tname, ename):
    """yield (config_desc, entry_offset, items[(item_off, name, dtype, data)]) ; values resolved via global pool"""
    _t, hsz, _sz, npk = struct.unpack_from('<HHII', d, 0)
    gp_off = hsz
    gpool = pool(d, gp_off)
    off = gp_off + struct.unpack_from('<I', d, gp_off + 4)[0]
    while off < len(d):
        t, phsz, psz = struct.unpack_from('<HHI', d, off)
        if t != 0x0200:
            off += psz; continue
        type_str = struct.unpack_from('<I', d, off + 268)[0]
        key_str = struct.unpack_from('<I', d, off + 276)[0]
        tpool = pool(d, off + type_str); kpool = pool(d, off + key_str)
        c = off + phsz
        while c < off + psz:
            ct, chsz, csz = struct.unpack_from('<HHI', d, c)
            if ct == 0x0201:  # RES_TABLE_TYPE_TYPE
                tid, _r0, _r1, ecount, estart = struct.unpack_from('<BBHII', d, c + 8)
                if tpool[tid - 1] == tname:
                    cfgsz = struct.unpack_from('<I', d, c + 20)[0]
                    cfg = d[c + 20:c + 20 + cfgsz].hex()
                    eo = struct.unpack_from('<%dI' % ecount, d, c + chsz)
                    for i, o in enumerate(eo):
                        if o == 0xffffffff: continue
                        e = c + estart + o
                        esz, eflags, ekey = struct.unpack_from('<HHI', d, e)
                        if kpool[ekey] != ename or not (eflags & 1): continue
                        _parent, cnt = struct.unpack_from('<II', d, e + 8)
                        items = []
                        for k in range(cnt):
                            io = e + esz + 12 * k
                            name, vsz, _z, dtype, data = struct.unpack_from('<IHBBI', d, io)
                            items.append((io, name, dtype, data, gpool[data] if dtype == 3 else hex(data)))
                        yield cfg, e, items
            c += csz
        off += psz


def names(d):
    """{resid: 'type/name'} for every entry of every package"""
    _t, hsz, _sz, npk = struct.unpack_from('<HHII', d, 0)
    off = hsz + struct.unpack_from('<I', d, hsz + 4)[0]
    out = {}
    while off < len(d):
        t, phsz, psz = struct.unpack_from('<HHI', d, off)
        if t != 0x0200:
            off += psz; continue
        pid = struct.unpack_from('<I', d, off + 8)[0]
        tpool = pool(d, off + struct.unpack_from('<I', d, off + 268)[0])
        kpool = pool(d, off + struct.unpack_from('<I', d, off + 276)[0])
        c = off + phsz
        while c < off + psz:
            ct, chsz, csz = struct.unpack_from('<HHI', d, c)
            if ct == 0x0201:
                tid, _r0, _r1, ecount, estart = struct.unpack_from('<BBHII', d, c + 8)
                eo = struct.unpack_from('<%dI' % ecount, d, c + chsz)
                for i, o in enumerate(eo):
                    if o == 0xffffffff: continue
                    k = struct.unpack_from('<I', d, c + estart + o + 4)[0]
                    out[(pid << 24) | (tid << 16) | i] = tpool[tid - 1] + '/' + kpool[k]
            c += csz
        off += psz
    return out


def main():
    cmd = sys.argv[1]
    if cmd == 'names':
        for k, v in sorted(names(open(sys.argv[2], 'rb').read()).items()):
            print('0x%08x %s' % (k, v))
    elif cmd == 'dump':
        d = open(sys.argv[2], 'rb').read()
        for cfg, e, items in bags(d, sys.argv[3], sys.argv[4]):
            print('config', cfg[:40], 'items', len(items))
            for it in items: print('   ', hex(it[1]), it[4])
    elif cmd == 'drop':
        d = bytearray(open(sys.argv[2], 'rb').read())
        tname, ename, drop = sys.argv[4], sys.argv[5], set(sys.argv[6:])
        found = 0
        for cfg, e, items in list(bags(bytes(d), tname, ename)):
            keep = [it for it in items if it[4] not in drop]
            if len(keep) == len(items): continue
            found += len(items) - len(keep)
            esz = struct.unpack_from('<H', d, e)[0]
            for k, it in enumerate(keep):
                io = e + esz + 12 * k
                name = 0x02000000 + k if (it[1] & 0xff000000) == 0x02000000 else it[1]   # ^index
                struct.pack_into('<IHBBI', d, io, name, 8, 0, it[2], it[3])
            for k in range(len(keep), len(items)):
                struct.pack_into('<IHBBI', d, e + esz + 12 * k, 0, 8, 0, 0, 0)
            struct.pack_into('<I', d, e + 12, len(keep))
            print('config', cfg[:40], len(items), '->', len(keep))
        if not found: sys.exit('nothing dropped')
        open(sys.argv[3], 'wb').write(d)


main()
