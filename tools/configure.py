#!/usr/bin/env python3
"""Stage 2: T110 configuration of the merged /system (build.prop, vold, features, links).

usage: configure.py <out_dir>        (operates on <out_dir>/system, after merge.py)
"""
import os, re, sys

S = os.path.join(sys.argv[1], 'system')
VERSION = 'v8'

# ---------------------------------------------------------------- build.prop
SET = {
    'ro.build.display.id': f'AOSP Honeycomb 3.1 (HMJ37) for SM-T110 {VERSION}',
    'ro.product.model': 'SM-T110',
    'ro.product.brand': 'samsung',
    'ro.product.name': 'goyawifixx',
    'ro.product.device': 'goyawifi',
    'ro.product.board': 'PXA986',
    'ro.build.product': 'goyawifi',
    'ro.product.locale.region': 'US',
    # hw_get_module() variant -> gralloc.mrvl / sensors.mrvl / audio.primary.mrvl
    'ro.board.platform': 'mrvl',
    'ro.build.characteristics': 'tablet,nosdcard',
    'ro.opengles.version': '131072',
    'wifi.interface': 'wlan0',
    'keyguard.no_require_sim': 'true',
}
DROP = {'rild.libpath', 'rild.libargs', 'ro.sectvout.enable', 'ro.build.buildtag'}
APPEND = f"""
# --- AOSP Honeycomb 3.1 on SM-T110 (PXA986) {VERSION} ---
# 600x1024 portrait panel shown as 1024x600 landscape (Samsung SurfaceFlinger rotation;
# hctouchd and sensors.mrvl already deliver landscape coordinates).
ro.sf.hwrotation=270
# Density: Honeycomb 3.1 only has tablet (xlarge) SystemUI layouts and sizes the screen
# from the full display; xlarge needs >=720dp on the short side. 133 is the largest that
# qualifies: (int)(600 / (133/160)) = 721dp. Tested on the device: 140 falls back to the
# phone-style UI. 120 (800dp) matches the 1280x800@160 tablet layouts exactly but is very
# small on a 7" panel.
ro.sf.lcd_density=133
ro.radio.noril=yes
ro.carrier=wifi-only
wifi.supplicant_scan_interval=60
"""


def patch_buildprop():
    p = os.path.join(S, 'build.prop')
    out, seen = [], set()
    for line in open(p).read().splitlines():
        m = re.match(r'\s*([^#=\s][^=]*?)\s*=\s*(.*)$', line)
        if m:
            k = m.group(1)
            if k in DROP:
                continue
            if k in SET:
                if k in seen:
                    continue
                line = f'{k}={SET[k]}'
                seen.add(k)
        out.append(line)
    for k, v in SET.items():
        if k not in seen:
            out.append(f'{k}={v}')
    open(p, 'w').write('\n'.join(out).rstrip() + '\n' + APPEND)


# ---------------------------------------------------------------- vold.fstab
VOLD = """## Vold 2.0 fstab for SM-T110 (AOSP Honeycomb 3.1 port)
## Internal storage is /data/media served on /mnt/sdcard by the sdcard (FUSE) daemon.
## dev_mount <label> <mount_point> <part> <sysfs_path1...>
## microSD slot (sdhci-pxav3.0 / mmc1):
dev_mount sdcard2 /mnt/sdcard/external_sd auto /devices/platform/sdhci-pxav3.0/mmc_host/mmc1
"""

# ---------------------------------------------------------------- features
# SM-T110: accelerometer only, Wi-Fi, BT, 5-point touch; camera not usable in HC (stub).
DROP_PERMS = ['android.hardware.camera.flash-autofocus.xml', 'android.hardware.camera.front.xml',
              'android.hardware.location.gps.xml', 'android.hardware.sensor.gyroscope.xml',
              'android.hardware.sensor.light.xml', 'android.hardware.usb.host.xml']
DROP_FEATURES = ['android.hardware.camera', 'android.hardware.camera.autofocus',
                 'android.hardware.camera.flash', 'android.hardware.sensor.compass',
                 'android.hardware.location.gps']
ACCEL = """<?xml version="1.0" encoding="utf-8"?>
<permissions>
    <feature name="android.hardware.sensor.accelerometer" />
</permissions>
"""


def patch_features():
    d = os.path.join(S, 'etc/permissions')
    for f in DROP_PERMS:
        p = os.path.join(d, f)
        if os.path.exists(p):
            os.remove(p)
    open(os.path.join(d, 'android.hardware.sensor.accelerometer.xml'), 'w').write(ACCEL)
    p = os.path.join(d, 'tablet_core_hardware.xml')
    t = open(p).read()
    for f in DROP_FEATURES:
        t, n = re.subn(r'\n[ \t]*<feature name="%s" />' % re.escape(f), '', t)
    open(p, 'w').write(t)


def main():
    patch_buildprop()
    open(os.path.join(S, 'etc/vold.fstab'), 'w').write(VOLD)
    patch_features()
    # libGLESv*_MRVL / libGLESv2SC have DT_NEEDED libEGL_MRVL.so: keep it findable in /system/lib
    l = os.path.join(S, 'lib/libEGL_MRVL.so')
    if os.path.lexists(l):
        os.remove(l)
    os.symlink('egl/libEGL_MRVL.so', l)
    print('configured')


main()
