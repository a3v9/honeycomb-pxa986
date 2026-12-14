import os, hashlib, sys, collections
def walk(root):
    out = {}
    for dp, dn, fn in os.walk(root):
        for f in fn:
            p = os.path.join(dp, f)
            if os.path.islink(p) or not os.path.isfile(p): continue
            out[os.path.relpath(p, root)] = p
    return out
def h(p): return hashlib.sha1(open(p,'rb').read()).hexdigest()
P = walk(sys.argv[1]); H = walk(sys.argv[2]); T = walk(sys.argv[3])
Th = collections.defaultdict(list)
for r,p in T.items(): Th[h(p)].append(r)
Hh = {h(p): r for r,p in H.items()}
res = collections.defaultdict(list)
for r,p in sorted(P.items()):
    if r.startswith(('app/','framework/','media/','fonts/','tts/','usr/share/zoneinfo','usr/srec','usr/icu')): continue
    x = h(p)
    if x in Th: res['T110' + ('' if r in Th[x] else ' (moved from '+Th[x][0]+')')].append(r)
    elif x in Hh: res['same-as-P7510'].append(r)
    elif r in H: res['P6200 (P7510 has own)'].append(r)
    elif r in T: res['MODIFIED-T110'].append(r)
    else: res['P6200/custom only'].append(r)
for k,v in res.items():
    print(f'### {k} ({len(v)})'); print(' '.join(v))
