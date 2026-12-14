import sys, zlib
d = open(sys.argv[1], 'rb').read()
i = d.find(b'IKCFG_ST')
if i < 0: sys.exit('no IKCONFIG')
print(zlib.decompressobj(31).decompress(d[i+8:]).decode())
