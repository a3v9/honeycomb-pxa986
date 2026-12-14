#!/usr/bin/env python3
"""Minimal Dalvik disassembler for one class/method in a .dex or .odex.
usage: dexdis.py file.(o)dex 'Lpkg/Class;' methodName"""
import struct
import sys

f, cls_name, meth_name = sys.argv[1], sys.argv[2], sys.argv[3]
raw = open(f, "rb").read()
if raw[:4] == b"dey\n":
    off, ln = struct.unpack_from("<II", raw, 8)
    d = raw[off:off + ln]
else:
    d = raw


def u(fmt, o): return struct.unpack_from(fmt, d, o)


def uleb(o):
    r = s = 0
    while True:
        b = d[o]; o += 1
        r |= (b & 0x7f) << s; s += 7
        if b < 0x80:
            return r, o


(str_sz, str_off, type_sz, type_off, proto_sz, proto_off, field_sz, field_off,
 meth_sz, meth_off, cls_sz, cls_off) = u("<12I", 0x38)


def string(i):
    o = u("<I", str_off + 4 * i)[0]
    n, o = uleb(o)
    return d[o:d.index(b"\0", o)].decode("utf8", "replace")


def typ(i): return string(u("<I", type_off + 4 * i)[0])


def field(i):
    c, t, n = u("<HHI", field_off + 8 * i)
    return f"{typ(c)}->{string(n)}:{typ(t)}"


def meth(i):
    c, p, n = u("<HHI", meth_off + 8 * i)
    return f"{typ(c)}->{string(n)}"


# format table: opcode -> (size_in_units, kind)
F = {}
def setf(ops, sz, k):
    for o in ops: F[o] = (sz, k)
setf([0x00, 0x0e], 1, "10x"); setf([0x01, 0x04, 0x07, 0x21] + list(range(0xb0, 0xd0)), 1, "12x")
setf([0x02, 0x05, 0x08], 2, "22x"); setf([0x03, 0x06, 0x09], 3, "32x")
setf([0x0a, 0x0b, 0x0c, 0x0d, 0x0f, 0x10, 0x11, 0x1d, 0x1e, 0x27], 1, "11x")
setf([0x12], 1, "11n"); setf([0x13, 0x16], 2, "21s"); setf([0x14, 0x17], 3, "31i"); setf([0x15, 0x19], 2, "21h")
setf([0x18], 5, "51l"); setf([0x1a], 2, "21c_s"); setf([0x1b], 3, "31c"); setf([0x1c, 0x1f, 0x22], 2, "21c_t")
setf([0x20, 0x23], 2, "22c_t"); setf([0x24], 3, "35c_t"); setf([0x25], 3, "3rc_t"); setf([0x26, 0x2b, 0x2c], 3, "31t")
setf([0x28], 1, "10t"); setf([0x29], 2, "20t"); setf([0x2a], 3, "30t"); setf(range(0x2d, 0x32), 2, "23x")
setf(range(0x32, 0x38), 2, "22t"); setf(range(0x38, 0x3e), 2, "21t"); setf(range(0x44, 0x52), 2, "23x")
setf(range(0x52, 0x60), 2, "22c_f"); setf(range(0x60, 0x6e), 2, "21c_f"); setf(range(0x6e, 0x73), 3, "35c_m")
setf(range(0x74, 0x79), 3, "3rc_m"); setf(range(0x7b, 0x90), 1, "12x"); setf(range(0x90, 0xb0), 2, "23x")
setf(range(0xd0, 0xd8), 2, "22s"); setf(range(0xd8, 0xe3), 2, "22b")
setf([0xe3, 0xe4, 0xe5, 0xe6, 0xe7, 0xe8, 0xe9, 0xea, 0xeb], 2, "22c_q"); setf([0xee], 3, "35mi")
setf([0xef], 3, "3rmi"); setf([0xf0], 3, "35c_m"); setf(range(0xf2, 0xf9), 2, "22c_q")
setf([0xf8, 0xf9], 3, "35ms"); setf([0xfa, 0xfb], 3, "3rms"); setf([0xfc, 0xfd, 0xfe], 2, "21c_f")
setf([0xf5, 0xf6, 0xf7], 2, "22c_q")
NAMES = {0x0e: "return-void", 0x0f: "return", 0x12: "const/4", 0x13: "const/16", 0x14: "const", 0x1a: "const-string",
         0x38: "if-eqz", 0x39: "if-nez", 0x3a: "if-ltz", 0x3b: "if-gez", 0x3c: "if-gtz", 0x3d: "if-lez",
         0x32: "if-eq", 0x33: "if-ne", 0x34: "if-lt", 0x35: "if-ge", 0x36: "if-gt", 0x37: "if-le",
         0x28: "goto", 0x29: "goto/16", 0x6e: "invoke-virtual", 0x6f: "invoke-super", 0x70: "invoke-direct",
         0x71: "invoke-static", 0x72: "invoke-interface", 0x0a: "move-result", 0x0c: "move-result-object",
         0x22: "new-instance", 0xee: "execute-inline", 0xf8: "invoke-virtual-quick", 0xf9: "invoke-virtual-quick/range",
         0xf0: "invoke-object-init", 0x5b: "iput-object"}
for o in range(0x52, 0x59): NAMES[o] = "iget" + ["", "-wide", "-object", "-boolean", "-byte", "-char", "-short"][o - 0x52]
for o in range(0x59, 0x60): NAMES[o] = "iput" + ["", "-wide", "-object", "-boolean", "-byte", "-char", "-short"][o - 0x59]
for o in range(0x60, 0x67): NAMES[o] = "sget" + ["", "-wide", "-object", "-boolean", "-byte", "-char", "-short"][o - 0x60]
for o in range(0x67, 0x6e): NAMES[o] = "sput" + ["", "-wide", "-object", "-boolean", "-byte", "-char", "-short"][o - 0x67]
QUICK = {0xf2: "iget-quick", 0xf3: "iget-wide-quick", 0xf4: "iget-object-quick", 0xf5: "iput-quick",
         0xf6: "iput-wide-quick", 0xf7: "iput-object-quick", 0xe3: "iget-volatile", 0xe8: "iget-wide-volatile"}
NAMES.update(QUICK)


def dis(code_off):
    regs, ins, outs, tries, dbg, n = u("<HHHHII", code_off)
    base = code_off + 16
    pc = 0
    while pc < n:
        w = u("<H", base + 2 * pc)[0]
        op = w & 0xff
        if op == 0 and w >> 8 in (1, 2, 3):   # payloads
            kind = w >> 8
            if kind == 1: sz, = u("<H", base + 2 * pc + 2); pc += sz * 2 + 4
            elif kind == 2: sz, = u("<H", base + 2 * pc + 2); pc += sz * 4 + 2
            else: ew, sz = u("<HI", base + 2 * pc + 2); pc += (sz * ew + 1) // 2 + 4
            continue
        size, k = F.get(op, (1, "?"))
        a = [u("<H", base + 2 * (pc + i))[0] for i in range(size)]
        nm = NAMES.get(op, f"op_{op:02x}")
        txt = ""
        if k == "21c_s": txt = f"v{w >> 8}, \"{string(a[1])}\""
        elif k == "21c_t": txt = f"v{w >> 8}, {typ(a[1])}"
        elif k == "21c_f": txt = f"v{w >> 8}, {field(a[1])}"
        elif k == "22c_f": txt = f"v{(w >> 8) & 15}, v{w >> 12}, {field(a[1])}"
        elif k == "22c_q": txt = f"v{(w >> 8) & 15}, v{w >> 12}, field@{a[1]:#x}"
        elif k in ("35c_m", "3rc_m"): txt = f"{meth(a[1])}  args={a[2]:#06x} n={w >> 12}"
        elif k in ("35ms", "3rms"): txt = f"vtable@{a[1]}  args={a[2]:#06x} n={w >> 12}"
        elif k == "35mi": txt = f"inline@{a[1]}  args={a[2]:#06x}"
        elif k == "21t": txt = f"v{w >> 8}, +{struct.unpack('<h', struct.pack('<H', a[1]))[0] + pc}"
        elif k == "22t": txt = f"v{(w >> 8) & 15}, v{w >> 12}, +{struct.unpack('<h', struct.pack('<H', a[1]))[0] + pc}"
        elif k == "10t": txt = f"+{struct.unpack('<b', bytes([w >> 8]))[0] + pc}"
        elif k == "20t": txt = f"+{struct.unpack('<h', struct.pack('<H', a[1]))[0] + pc}"
        elif k == "11n": txt = f"v{(w >> 8) & 15}, #{(w >> 12) if (w >> 12) < 8 else (w >> 12) - 16}"
        elif k == "21s": txt = f"v{w >> 8}, #{struct.unpack('<h', struct.pack('<H', a[1]))[0]}"
        elif k == "11x": txt = f"v{w >> 8}"
        elif k == "31i": txt = f"v{w >> 8}, #{a[1] | (a[2] << 16):#010x}"
        elif k == "12x": txt = f"v{(w >> 8) & 15}, v{w >> 12}"
        print(f"  {pc:4d}: {nm:28s} {txt}")
        pc += size


for i in range(cls_sz):
    ci, acc, sup, ifo, srcf, anno, cdata, sv = u("<8I", cls_off + 32 * i)
    if typ(ci) != cls_name or not cdata:
        continue
    o = cdata
    sf, o = uleb(o); inf, o = uleb(o); dm, o = uleb(o); vm, o = uleb(o)
    for _ in range(sf + inf):
        _, o = uleb(o); _, o = uleb(o)
    midx = 0
    for j in range(dm + vm):
        if j == dm:
            midx = 0
        diff, o = uleb(o); midx += diff
        _, o = uleb(o); co, o = uleb(o)
        if meth(midx).endswith("->" + meth_name) and co:
            print(meth(midx))
            dis(co)
