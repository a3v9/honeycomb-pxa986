#!/usr/bin/env python3
"""Stage 1: build the merged /system tree for "AOSP Honeycomb 3.1 on SM-T110".

base     = GT-P7510 Google Experience 3.1 (HMJ37.UEKF3) /system  (vanilla Honeycomb UI)
hardware = T110 bits taken from the working P6200-to-T110 3.2 port (kernel-side glue,
           Vivante GPU, Marvell audio/wifi/bt, custom hc* daemons, shims).

usage: merge.py <p7510_system_dir> <p6200port_system_dir> <out_dir>
Writes <out_dir>/system (files) and <out_dir>/removed.txt / added.txt.
"""
import os, shutil, sys, fnmatch

H, P, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
S = os.path.join(OUT, 'system')

# ---- 1. P7510 pieces that only make sense on Tegra 2 / the P7510 hardware -------------
REMOVE = [
    # Tegra GPU / multimedia / Nvidia runtime
    'lib/libnv*', 'lib/libcgdrv.so', 'lib/egl/libEGL_tegra.so', 'lib/egl/libGLESv1_CM_tegra.so',
    'lib/egl/libGLESv2_tegra.so', 'lib/libstagefrighthw.so',
    'lib/hw/*.tegra.so', 'lib/hw/*.p3.so', 'lib/hw/gps.*',
    'bin/nv_hciattach', 'bin/nvrm_daemon', 'bin/nvtest', 'bin/tegrastats',
    'etc/firmware/nv*', 'etc/firmware/bcm4330B1.hcd',
    # Broadcom BT/WiFi + GPS tooling (T110 is Marvell SD8777, no GPS chip support in HC)
    'bin/brcm_patchram_plus', 'bin/bcm_dut', 'bin/gpsd', 'etc/gps.xml', 'etc/gps.conf',
    'bin/wlandutservice', 'bin/mfgloader', 'etc/wifi/*',
    # Tegra camera (libcameraservice -> libseccameraadaptor -> libcamera -> libnvomx...)
    'lib/libcamera.so',
    # Samsung factory / test / bloat apps of the P7510 build (not part of vanilla HC)
    'app/Factory.*', 'app/FactoryTest.*', 'app/lcdTest.*', 'app/WlanTest.*', 'app/BluetoothTest.*',
    'app/serviceModeApp.*', 'app/syncmldm.*', 'app/fotaclient.*', 'app/PhoneCrashNotifier.*',
    'app/PhoneErrService.*', 'app/Phone_Util.*', 'app/SerialNumberLabelIndicator.*',
    'app/InputEventApp.*', 'app/DataCreate.*', 'app/AngryGPS.*', 'app/PCWClientS.apk',
    'app/SamsungApps.apk', 'app/SamsungAppsUNA.apk', 'app/MusicHub.apk', 'app/Kindle-20110412.apk',
    'app/amazonmp3_2.0.4.apk', 'app/WeatherBugTablet.apk', 'app/Pulse.apk', 'app/Quickoffice.apk',
    'app/PolarisOffice.apk', 'app/MediaUploader.apk',
    # Samsung-only apps (checked: nothing in framework/apps depends on them being present)
    'app/AxT9IME.*',          # Samsung keyboard -> Google's HC keyboard (LatinImeGoogle) becomes default
    'app/Camera.*',           # Samsung camera (com.sec.android.app.camera); no camera HAL anyway
    'app/SecPhone.*', 'app/Preconfig.*', 'app/Personalization.*',   # modem/CSC secret-code tools
    'app/shutdown.*',         # Samsung shutdown-sound setting (secret code only)
    'app/signin.*',           # Samsung account (Settings checks with getPackageInfo)
    # P7510 media: Samsung qmg boot/charging animations (AOSP bootanimation is used instead)
    'media/*.qmg',
    'bin/samsungani', 'bin/InputDispatcher_test', 'bin/omx_tests',
]

# ---- 2. T110 hardware layer, taken verbatim from the working 3.2 port --------------
TAKE = [
    # GPU: Vivante GC1000 (T110 4.2 blobs, HC-shimmed by the P6200 port) -> HW acceleration
    'lib/egl/libEGL_MRVL.so', 'lib/egl/libGLESv1_CM_MRVL.so', 'lib/egl/libGLESv2_MRVL.so',
    'lib/egl/egl.cfg', 'lib/libGAL.so', 'lib/libgcu.so', 'lib/libgputex.so', 'lib/libGLESv2SC.so',
    'lib/libhcshim.so', 'lib/hw/gralloc.mrvl.so',
    # sensors / lights
    'lib/hw/sensors.mrvl.so', 'lib/hw/lights.default.so',
    # audio: HC AudioHardwareInterface bridge -> T110 audio.primary (ALSA, Marvell paths)
    'lib/libaudio.so', 'lib/hw/audio.primary.mrvl.so', 'lib/hw/audio_path.*.mrvl.so',
    'lib/hw/alsa.default.so', 'lib/hw/acoustics.default.so',
    'lib/libasound.so', 'lib/libaudioutils.so', 'lib/libacoustic.so', 'lib/libaudiodebugtool.so',
    'lib/libsamsungSoundbooste2.so', 'lib/libsamsungRecord.so', 'lib/libspeexresampler.so',
    'lib/lib_SamsungRec_V03011b.so', 'lib/lib_Samsung_SB_AM_for_ICS_v04004.so', 'lib/libacm.so',
    'lib/libippsp.so', 'lib/libippvp.so', 'lib/libmiscgen.so', 'lib/libxml2.so',
    'lib/libMarvellWireless.so',   # needed by audio_path.vt.mrvl.so
    'usr/lib/alsa-lib/*', 'usr/share/alsa/*', 'usr/share/alsa/*/*',
    'etc/asound.conf', 'etc/audio/*', 'etc/audio_VR/*', 'etc/audio_*.xml',
    # power/wakelocks/vibrator/wifi loader (patched HC libhardware_legacy) + bluetooth power
    'lib/libhardware_legacy.so', 'lib/libbluedroid.so',
    # Wi-Fi: Marvell SD8777 firmware, HC-ctrl-iface wpa_supplicant, loader script
    'etc/wifi/*', 'etc/firmware/mrvl/*', 'bin/wpa_supplicant', 'etc/hc_wifi.sh', 'bin/hcinsmod', 'bin/busybox',
    # Bluetooth: mbtchar0 <-> VHCI bridge
    'bin/port_btbridge', 'lib/modules/port_vhci.ko', 'etc/hc_bt.sh',
    # bluez: the P6200 build, proven on this chip/bridge. The P7510 bluetoothd emits an empty
    # adapter "UUIDs" property while Bluetooth is turning on; Samsung's BluetoothService
    # (3.1 and 3.2 alike) passes it to convertStringToParcelUuid(null) -> NullPointerException
    # in the BT EventLoop JNI callback -> dalvik abort of system_server (crash loop with BT on).
    'bin/bluetoothd', 'lib/libbluetoothd.so', 'lib/libbluetooth.so', 'lib/bluez-plugin/*',
    'lib/libbt-aptx-2.3.so', 'etc/bluetooth/*',
    # screen on/off, touchscreen protocol B->A, adb switch, touch controller suspend
    'bin/hcpowerd', 'bin/hctouchd', 'bin/hcadbd', 'lib/modules/hc_tsp.ko',
    # input configuration
    'usr/idc/*', 'usr/keylayout/gpio-keys.kl', 'usr/keylayout/pxa27x-keypad.kl',
]


def rel_walk(root):
    for dp, dn, fn in os.walk(root):
        for n in dn + fn:
            yield os.path.relpath(os.path.join(dp, n), root)


def main():
    if os.path.exists(S):
        shutil.rmtree(S)
    shutil.copytree(H, S, symlinks=True)
    removed, added = [], []
    for r in sorted(rel_walk(S), reverse=True):
        if any(fnmatch.fnmatchcase(r, pat) for pat in REMOVE):
            p = os.path.join(S, r)
            if os.path.isdir(p) and not os.path.islink(p):
                continue
            os.remove(p)
            removed.append(r)
    for r in sorted(rel_walk(P)):
        src = os.path.join(P, r)
        if os.path.isdir(src) or not any(fnmatch.fnmatchcase(r, pat) for pat in TAKE):
            continue
        dst = os.path.join(S, r)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.lexists(dst):
            os.remove(dst)
        shutil.copy2(src, dst)
        added.append(r)
    # files built from src/ by this port (see src/*.c)
    built = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build')
    for r, b in [('lib/libcamera.so', 'libcamera.so')]:
        shutil.copy2(os.path.join(built, b), os.path.join(S, r))
        added.append(r)
    for pat in TAKE:
        if not any(fnmatch.fnmatchcase(a, pat) for a in added):
            sys.exit(f'TAKE pattern matched nothing: {pat}')
    open(os.path.join(OUT, 'removed.txt'), 'w').write('\n'.join(removed) + '\n')
    open(os.path.join(OUT, 'added.txt'), 'w').write('\n'.join(added) + '\n')
    print(f'removed {len(removed)}, added/replaced {len(added)}')


main()
