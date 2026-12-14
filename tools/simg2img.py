import struct, sys
def conv(src, dst):
    with open(src,'rb') as f, open(dst,'wb') as o:
        magic, maj, mnr, fhs, chs, bs, tblk, tch, crc = struct.unpack('<IHHHHIIII', f.read(28))
        assert magic == 0xED26FF3A, 'not sparse'
        f.seek(fhs)
        for _ in range(tch):
            ct, _r, csz, tsz = struct.unpack('<HHII', f.read(12)); f.seek(chs-12,1)
            n = csz*bs; data = tsz-chs
            if ct == 0xCAC1:
                while n: b=f.read(min(n,1<<24)); o.write(b); n-=len(b)
            elif ct == 0xCAC2:
                fill=f.read(4)*(bs//4); 
                for _ in range(csz): o.write(fill)
            elif ct == 0xCAC3: o.seek(n,1)
            elif ct == 0xCAC4: f.seek(data,1)
        o.truncate(tblk*bs)
conv(sys.argv[1], sys.argv[2])
