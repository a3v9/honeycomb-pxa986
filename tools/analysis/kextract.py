import sys, zlib
d = open(sys.argv[1], 'rb').read()
i = d.find(b'\x1f\x8b\x08')
while i != -1:
    try:
        out = zlib.decompressobj(31).decompress(d[i:])
        if len(out) > 1_000_000:
            open(sys.argv[2], 'wb').write(out); print('decompressed at', i, len(out)); break
    except Exception:
        pass
    i = d.find(b'\x1f\x8b\x08', i + 1)
