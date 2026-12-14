"""Static dynamic-link check for an Android 4.4 /system tree.

Mimics the KitKat bionic linker: an undefined (non-weak) symbol must be found
in the object itself, or in one of its *direct* DT_NEEDED libraries
(searched in /vendor/lib then /system/lib).  Symbols that only the host
executable could provide are reported too, so compare against a baseline.

usage: linkcheck.py <system_dir> [<out.json>]
"""
import json
import os
import subprocess
import sys

DL_BUILTINS = {"dlopen", "dlclose", "dlsym", "dlerror", "dladdr",
               "dl_unwind_find_exidx", "dl_iterate_phdr"}


def is_elf(p):
    try:
        with open(p, "rb") as f:
            return f.read(4) == b"\x7fELF"
    except OSError:
        return False


_cache = {}


def info(p):
    if p in _cache:
        return _cache[p]
    env = dict(os.environ, LC_ALL="C")
    d = subprocess.run(["readelf", "-d", "-W", p], capture_output=True, text=True, env=env).stdout
    needed = [l.split("[", 1)[1].split("]", 1)[0] for l in d.splitlines() if "(NEEDED)" in l]
    s = subprocess.run(["readelf", "--dyn-syms", "-W", p], capture_output=True, text=True, env=env).stdout
    defined, undef = set(), set()
    for l in s.splitlines():
        f = l.split()
        if len(f) < 8 or not f[0].rstrip(":").isdigit():
            continue
        bind, ndx, name = f[4], f[6], f[7].split("@")[0]
        if not name:
            continue
        if ndx == "UND":
            if bind == "GLOBAL":
                undef.add(name)
        elif bind in ("GLOBAL", "WEAK"):
            defined.add(name)
    _cache[p] = (needed, defined, undef)
    return _cache[p]


def check(root, preload=()):
    """preload: libraries (relative to root) loaded via LD_PRELOAD; their symbols are global."""
    search = [os.path.join(root, "vendor/lib"), os.path.join(root, "lib")]
    pre = set()
    for p in preload:
        if os.path.exists(os.path.join(root, p)):
            pre |= info(os.path.join(root, p))[1]
    res = {}
    for dp, _, files in os.walk(root):
        for fn in files:
            p = os.path.join(dp, fn)
            if os.path.islink(p) or not is_elf(p):
                continue
            rel = os.path.relpath(p, root)
            if rel.startswith("lib/modules/") or fn.endswith(".ko") or rel.endswith(".o"):
                continue
            needed, defined, undef = info(p)
            miss_libs, avail = [], set(defined) | pre
            for n in needed:
                for sp in search:
                    q = os.path.join(sp, n)
                    if os.path.exists(q):
                        avail |= info(q)[1]
                        break
                else:
                    miss_libs.append(n)
            unres = sorted(u for u in undef - avail if u not in DL_BUILTINS)
            if miss_libs or unres:
                res[rel] = {"missing_libs": miss_libs, "unresolved": unres}
    return res


if __name__ == "__main__":
    r = check(sys.argv[1], preload=["lib/libt110shim.so"])
    if len(sys.argv) > 2:
        json.dump(r, open(sys.argv[2], "w"), indent=1, sort_keys=True)
    print(f"{len(r)} objects with problems")
