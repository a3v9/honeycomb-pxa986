#!/usr/bin/env python3
"""Turn the finished T110 /system tree into the GT-I8200 (S3 Mini VE, goldenve3g) one.

Same SoC/GPU/codec/partition layout; differences handled here:
  - sensors / audio HAL / audio paths / sound booster: the I8200's own blobs, adapted the way
    the P6200-to-T110 port adapted the T110 ones (DT_NEEDED libstdc++.so -> libhcshim.so,
    libsamsungSoundbooster.so -> libsamsungSoundbooste2.so, both in place, same length)
  - Wi-Fi/BT: Marvell SD8787 firmware instead of SD8777
  - keys: I8200 pxa27x-keypad.kl, no gpio-keys.kl (menu/back are touch keys -> Generic.kl)
  - port_vhci.ko: vermagic re-tagged to the I8200 kernel (3.4.5-2824661, same config family,
    no MODVERSIONS); hc_tsp.ko dropped (it drives the T110's Zinitix bt532 touch IC)
  - build.prop: GT-I8200 identity, portrait-native panel (no hwrotation), tablet-UI density
  - GPU: the T110 port's Vivante stack is kept (same Vivante 4.6.9:4651 as the I8200 galcore.ko)

usage: overlay_i8200.py <t110_out_dir> <i8200_out_dir> <i8200_stock_system> <version>
"""
import os, re, shutil, sys

SRC, DST, I8, VERSION = sys.argv[1:5]
S = os.path.join(DST, 'system')
DENSITY = 106   # 480px short side: (int)(480/(106/160)) = 724dp >= 720 -> Honeycomb tablet UI


def rename_needed(path, old, new):
    d = bytearray(open(path, 'rb').read())
    assert len(old) == len(new)
    o, n = old.encode() + b'\0', new.encode() + b'\0'
    i = d.find(b'\0' + o)
    assert i != -1 and d.find(b'\0' + o, i + 1) == -1, (path, old)
    d[i + 1:i + 1 + len(o)] = n
    open(path, 'wb').write(d)


def take(rel, dst_rel=None):
    dst = os.path.join(S, dst_rel or rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.lexists(dst):
        os.remove(dst)
    shutil.copy2(os.path.join(I8, rel), dst)
    return dst


def main():
    if os.path.exists(DST):
        shutil.rmtree(DST)
    shutil.copytree(SRC, DST, symlinks=True, ignore=shutil.ignore_patterns('system.tar'))
    added = set(open(os.path.join(DST, 'added.txt')).read().split())

    # --- HALs ---
    p = take('lib/hw/sensors.mrvl.so')
    rename_needed(p, 'libstdc++.so', 'libhcshim.so')
    p = take('lib/hw/audio.primary.mrvl.so')
    rename_needed(p, 'libstdc++.so', 'libhcshim.so')
    rename_needed(p, 'libsamsungSoundbooster.so', 'libsamsungSoundbooste2.so')
    for f in sorted(os.listdir(os.path.join(I8, 'lib/hw'))):
        if f.startswith('audio_path.') and f.endswith('.mrvl.so'):
            take('lib/hw/' + f)
    p = take('lib/libsamsungSoundbooster.so', 'lib/libsamsungSoundbooste2.so')
    rename_needed(p, 'libstdc++.so', 'libhcshim.so')
    take('lib/lib_Samsung_SB_AM_for_ICS_v03008.so')
    os.remove(os.path.join(S, 'lib/lib_Samsung_SB_AM_for_ICS_v04004.so'))

    # --- audio configuration: every T110 file the port carries gets its I8200 version ---
    n = 0
    for root in ('etc/audio', 'etc/audio_VR'):
        for f in os.listdir(os.path.join(S, root)):
            if os.path.exists(os.path.join(I8, root, f)):
                take(f'{root}/{f}'); n += 1
    for f in os.listdir(os.path.join(S, 'etc')):
        if re.match(r'audio_.*\.xml$|asound\.conf$', f) and os.path.exists(os.path.join(I8, 'etc', f)):
            take('etc/' + f); n += 1
    print('audio config files from I8200:', n)

    # --- Wi-Fi / BT firmware (SD8787) ---
    fw = os.path.join(S, 'etc/firmware/mrvl')
    shutil.rmtree(fw)
    for f in sorted(os.listdir(os.path.join(I8, 'etc/firmware/mrvl'))):
        take('etc/firmware/mrvl/' + f)

    # --- input ---
    os.remove(os.path.join(S, 'usr/keylayout/gpio-keys.kl'))
    take('usr/keylayout/pxa27x-keypad.kl')

    # --- kernel modules ---
    os.remove(os.path.join(S, 'lib/modules/hc_tsp.ko'))
    p = os.path.join(S, 'lib/modules/port_vhci.ko')
    d = open(p, 'rb').read()
    assert d.count(b'vermagic=3.4.5-2396475 ') == 1
    open(p, 'wb').write(d.replace(b'vermagic=3.4.5-2396475 ', b'vermagic=3.4.5-2824661 '))

    # --- build.prop ---
    bp = os.path.join(S, 'build.prop')
    t = open(bp).read()
    for k, v in {'ro.build.display.id': f'AOSP Honeycomb 3.1 (HMJ37) for GT-I8200 {VERSION}',
                 'ro.product.model': 'GT-I8200', 'ro.product.name': 'goldenve3gxx',
                 'ro.product.device': 'goldenve3g', 'ro.build.product': 'goldenve3g'}.items():
        t, c = re.subn(r'(?m)^%s=.*$' % re.escape(k), f'{k}={v}', t)
        assert c == 1, k
    a = t.index('# --- AOSP Honeycomb 3.1 on SM-T110')
    t = t[:a] + f"""# --- AOSP Honeycomb 3.1 on GT-I8200 (S3 Mini VE, PXA986) {VERSION} ---
# 480x800 portrait panel, used in its native orientation (no ro.sf.hwrotation).
# Honeycomb 3.1 only has tablet (xlarge) SystemUI layouts: xlarge needs >=720dp on the short
# side -> {DENSITY}: (int)(480 / ({DENSITY}/160)) = {int(480 / (DENSITY / 160))}dp. Higher -> phone-style UI.
ro.sf.lcd_density={DENSITY}
ro.radio.noril=yes
ro.carrier=wifi-only
wifi.supplicant_scan_interval=60
"""
    assert not re.search(r'(?m)^ro.sf.hwrotation=', t)
    open(bp, 'w').write(t)

    # files this overlay replaced keep their port perms entry (same path) or get defaults
    open(os.path.join(DST, 'added.txt'), 'w').write('\n'.join(sorted(added)) + '\n')
    print('I8200 overlay done')


main()
