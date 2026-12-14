#!/usr/bin/env python3
"""Write a short silent Ogg Vorbis file with the system libvorbisenc, then decode it back
with libvorbisfile to check it is valid and silent.   usage: silent_ogg.py <out.ogg> [seconds]"""
import ctypes as C, sys

ogg = C.CDLL('libogg.so.0'); vb = C.CDLL('libvorbis.so.0')
enc = C.CDLL('libvorbisenc.so.2'); vf = C.CDLL('libvorbisfile.so.3')


class OggPacket(C.Structure):
    _fields_ = [('packet', C.c_void_p), ('bytes', C.c_long), ('b_o_s', C.c_long), ('e_o_s', C.c_long),
                ('granulepos', C.c_int64), ('packetno', C.c_int64)]


class OggPage(C.Structure):
    _fields_ = [('header', C.POINTER(C.c_ubyte)), ('header_len', C.c_long),
                ('body', C.POINTER(C.c_ubyte)), ('body_len', C.c_long)]


def blob(): return C.create_string_buffer(16384)   # opaque libvorbis/libogg state structs


def encode(path, seconds, rate=44100):
    vi, vc, vd, vblk, os_ = blob(), blob(), blob(), blob(), blob()
    vb.vorbis_info_init(vi)
    assert enc.vorbis_encode_init_vbr(vi, 1, rate, C.c_float(0.1)) == 0
    vb.vorbis_comment_init(vc)
    vb.vorbis_comment_add_tag(vc, b'TITLE', b'silence')
    assert vb.vorbis_analysis_init(vd, vi) == 0
    vb.vorbis_block_init(vd, vblk)
    ogg.ogg_stream_init(os_, 0x54313130)
    out = bytearray()
    pg = OggPage()

    def flush(fn):
        while fn(os_, C.byref(pg)):
            out.extend(C.string_at(pg.header, pg.header_len)); out.extend(C.string_at(pg.body, pg.body_len))

    h, hc, hs = OggPacket(), OggPacket(), OggPacket()
    vb.vorbis_analysis_headerout(vd, vc, C.byref(h), C.byref(hc), C.byref(hs))
    for p in (h, hc, hs):
        ogg.ogg_stream_packetin(os_, C.byref(p))
    flush(ogg.ogg_stream_flush)

    vb.vorbis_analysis_buffer.restype = C.POINTER(C.POINTER(C.c_float))
    n, chunk = int(rate * seconds), 1024
    op = OggPacket()
    while True:
        k = min(chunk, n)
        if k:
            buf = vb.vorbis_analysis_buffer(vd, k)
            C.memset(buf[0], 0, k * 4)
        vb.vorbis_analysis_wrote(vd, k)
        n -= k
        while vb.vorbis_analysis_blockout(vd, vblk) == 1:
            vb.vorbis_analysis(vblk, None)
            vb.vorbis_bitrate_addblock(vblk)
            while vb.vorbis_bitrate_flushpacket(vd, C.byref(op)):
                ogg.ogg_stream_packetin(os_, C.byref(op))
                flush(ogg.ogg_stream_pageout)
        if k == 0:
            break
    flush(ogg.ogg_stream_flush)
    open(path, 'wb').write(out)


def verify(path):
    f = blob()
    assert vf.ov_fopen(path.encode(), f) == 0, 'not a valid Ogg Vorbis file'
    vf.ov_time_total.restype = C.c_double
    secs = vf.ov_time_total(f, -1)
    buf = C.create_string_buffer(8192); cur = C.c_int(0); peak = 0; total = 0
    while True:
        r = vf.ov_read(f, buf, 8192, 0, 2, 1, C.byref(cur))
        if r <= 0:
            assert r == 0, r
            break
        s = memoryview(buf.raw[:r]).cast('h'); total += len(s)
        peak = max(peak, max(abs(x) for x in s))
    vf.ov_clear(f)
    return secs, total, peak


if __name__ == '__main__':
    out = sys.argv[1]
    encode(out, float(sys.argv[2]) if len(sys.argv) > 2 else 0.25)
    secs, samples, peak = verify(out)
    assert peak == 0, peak
    print(f'{out}: valid Vorbis, {secs:.3f}s, {samples} samples, peak {peak}')
