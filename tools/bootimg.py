#!/usr/bin/env python3
"""Minimal Android boot.img (header v0) unpack / repack."""
import struct, sys, os, hashlib
HDR = '<8s10I16s512s32s'
def unpack(img, out):
    d = open(img, 'rb').read()
    f = struct.unpack_from(HDR, d)
    magic, ks, ka, rs, ra, ss, sa, ta, ps, dt, _u, name, cmd, idv = f
    assert magic == b'ANDROID!', magic
    pg = lambda n: (n + ps - 1) // ps * ps
    os.makedirs(out, exist_ok=True)
    off = ps
    open(f'{out}/kernel', 'wb').write(d[off:off+ks]); off += pg(ks)
    open(f'{out}/ramdisk', 'wb').write(d[off:off+rs]); off += pg(rs)
    if ss: open(f'{out}/second', 'wb').write(d[off:off+ss]); off += pg(ss)
    if dt: open(f'{out}/dt', 'wb').write(d[off:off+dt]); off += pg(dt)
    meta = dict(kernel_addr=ka, ramdisk_addr=ra, second_addr=sa, tags_addr=ta, page=ps,
                name=name.rstrip(b'\0').decode(), cmdline=cmd.rstrip(b'\0').decode(), second=bool(ss), dt=bool(dt),
                tail_after=off, total=len(d))
    open(f'{out}/meta.txt', 'w').write(repr(meta))
    print(meta)
def repack(dir_, img):
    meta = eval(open(f'{dir_}/meta.txt').read())
    ps = meta['page']
    k = open(f'{dir_}/kernel', 'rb').read(); r = open(f'{dir_}/ramdisk', 'rb').read()
    s = open(f'{dir_}/second', 'rb').read() if meta['second'] else b''
    t = open(f'{dir_}/dt', 'rb').read() if meta['dt'] else b''
    sha = hashlib.sha1()
    for blob in (k, r, s):
        sha.update(blob); sha.update(struct.pack('<I', len(blob)))
    if t: sha.update(t); sha.update(struct.pack('<I', len(t)))
    hdr = struct.pack(HDR, b'ANDROID!', len(k), meta['kernel_addr'], len(r), meta['ramdisk_addr'], len(s),
                      meta['second_addr'], meta['tags_addr'], ps, len(t), 0, meta['name'].encode(),
                      meta['cmdline'].encode(), sha.digest())
    pad = lambda b: b + b'\0' * ((-len(b)) % ps)
    out = pad(hdr) + pad(k) + pad(r) + (pad(s) if s else b'') + (pad(t) if t else b'')
    open(img, 'wb').write(out); print('wrote', img, len(out))
if __name__ == '__main__':
    {'unpack': unpack, 'repack': repack}[sys.argv[1]](sys.argv[2], sys.argv[3])
