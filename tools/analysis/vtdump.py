import subprocess, sys, re, struct
def run(*a): return subprocess.run(a, capture_output=True, text=True, env={'LC_ALL':'C'}).stdout
def vtables(path, pat):
    syms = {}
    byaddr = {}
    for l in run('readelf','-sW','--dyn-syms',path).splitlines():
        f = l.split()
        if len(f) >= 8 and f[0].rstrip(':').isdigit():
            v = int(f[1],16); sz = int(f[2]) if f[2].isdigit() else int(f[2],16)
            syms[f[7]] = (v, sz)
            if f[3] == 'FUNC' and v: byaddr[v & ~1] = f[7]
    rel = {}
    for l in run('readelf','-rW',path).splitlines():
        f = l.split()
        if len(f) >= 3 and re.fullmatch(r'[0-9a-f]{8}', f[0]):
            off = int(f[0],16)
            if f[2] == 'R_ARM_ABS32' and len(f) >= 5: rel[off] = f[4]
            elif f[2] == 'R_ARM_RELATIVE': rel[off] = None
    data = open(path,'rb').read()
    # map vaddr->file offset via program headers
    segs = []
    for l in run('readelf','-lW',path).splitlines():
        f = l.split()
        if f and f[0] == 'LOAD': segs.append((int(f[2],16), int(f[1],16), int(f[4],16)))
    def rd(va):
        for v,o,s in segs:
            if v <= va < v+s: return struct.unpack_from('<I', data, o+va-v)[0]
    for name,(va,sz) in sorted(syms.items()):
        if not name.startswith('_ZTV') or not re.search(pat, name) or not va: continue
        print('##', name, sz//4)
        for i in range(2, sz//4):
            a = va + 4*i
            r = rel.get(a, 'none')
            if r is None: r = byaddr.get(rd(a) & ~1, hex(rd(a)))
            elif r == 'none': r = hex(rd(a) or 0)
            print('  ', i-2, r)
vtables(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '.')
