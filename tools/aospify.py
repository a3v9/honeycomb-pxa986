#!/usr/bin/env python3
"""Stage 2b: replace the Samsung sound pack and wallpapers of the P7510 build with AOSP ones
taken from Honeycomb x86 3.2.2 (HLK75D, an AOSP build).

usage: aospify.py <out_dir> <x86_system_dir> <silence.ogg>

Sounds: every AOSP-named file in the P7510 build is already byte-identical to AOSP; the
Samsung sounds are 25 extra files, mostly TW_*.ogg, that Samsung's framework plays instead.
Files referenced by code keep their name (Samsung code may not survive a missing file) and
get the AOSP sound for the same event, or silence where AOSP plays nothing.
Wallpapers: images are replaced inside the APKs. System APKs are only signature-checked on
AndroidManifest.xml (PackageParser, PARSE_IS_SYSTEM), and odex files do not depend on the APK.
"""
import os, shutil, sys, zipfile

OUT, X86, SILENCE = sys.argv[1:4]
S = os.path.join(OUT, 'system')
UI, XUI = os.path.join(S, 'media/audio/ui'), os.path.join(X86, 'media/audio/ui')

SOUND_MAP = {                       # Samsung file (kept name) -> AOSP source (or None = silence)
    'TW_Touch.ogg': 'Effect_Tick.ogg',            # touch feedback (AudioService)
    'S_SIP.ogg': 'KeypressStandard.ogg',          # on-screen keyboard key
    'TW_Unlock_Glass.ogg': 'Unlock.ogg', 'TW_Unlock_Puzzle.ogg': 'Unlock.ogg',
    'TW_Low_Battery.ogg': 'LowBattery.ogg', 'TW_Battery_caution.ogg': 'LowBattery.ogg',
    'camera_click.ogg': 'camera_click.ogg',       # differs from AOSP
    'Charger_Connection.ogg': None,               # AOSP: no sound
    'Insert.ogg': None,                           # AOSP: no sound
    'TW_Call_Disconnect.ogg': None,               # Wi-Fi only
    'Cam_Start.ogg': None, 'Cam_Stop.ogg': None, 'Shutter.ogg': None,   # libcameraservice (no camera)
}
SOUND_DELETE = ['16_Voice_Ready.ogg', '17_Voice_Success.ogg', '18_Voice_Error.ogg',
                '19_Zero_Clickr_Ready.ogg', 'Alert_on_call.ogg', 'Auto_focus.ogg', 'Auto_focus_error.ogg',
                'Call_Connect.ogg', 'Camera_Timer.ogg', 'New_chat.ogg', 'Sent_chat.ogg',
                'Shutter_multiple.ogg', 'TW_Error.ogg']   # referenced by nothing left in /system

GOOGLE = 'res/drawable-xlarge-nodpi/'
DEFAULT_WP = GOOGLE + 'glowy_hex.jpg'        # == AOSP framework-res default_wallpaper (x86 build)
# Samsung's 5 wallpaper-picker slots get Google's Honeycomb tablet wallpapers (already in Launcher2)
PICKER = ['glowy_hex', 'bluecrystal', 'bucky', 'lotus', 'village']


def patch_apk(path, repl):
    """Rewrite an APK replacing entries' contents; same order/compression, stored entries 4-aligned."""
    tmp = path + '.tmp'
    with zipfile.ZipFile(path) as zin, open(tmp, 'wb') as f:
        zout = zipfile.ZipFile(f, 'w')
        left = set(repl)
        for zi in zin.infolist():
            data = repl.get(zi.filename)
            if data is None:
                data = zin.read(zi)
            else:
                left.discard(zi.filename)
            ni = zipfile.ZipInfo(zi.filename, zi.date_time)
            ni.compress_type, ni.external_attr, ni.create_system = zi.compress_type, zi.external_attr, zi.create_system
            if ni.compress_type == zipfile.ZIP_STORED:
                hdr = f.tell() + 30 + len(ni.filename.encode())
                ni.extra = b'\0' * ((-hdr) % 4)
            zout.writestr(ni, data)
        zout.close()
        assert not left, left
    os.replace(tmp, path)


def main():
    for name, src in SOUND_MAP.items():
        dst = os.path.join(UI, name)
        assert os.path.exists(dst), name
        shutil.copyfile(os.path.join(XUI, src) if src else SILENCE, dst)
    for name in SOUND_DELETE:
        os.remove(os.path.join(UI, name))

    l2 = os.path.join(S, 'app/Launcher2.apk')
    with zipfile.ZipFile(l2) as z:
        img = {n: z.read(GOOGLE + n + '.jpg') for n in PICKER}
        small = {n: z.read(GOOGLE + n + '_small.jpg') for n in PICKER}
    with zipfile.ZipFile(os.path.join(X86, 'framework/framework-res.apk')) as z:
        aosp_default = z.read('res/drawable-xlarge-nodpi/default_wallpaper.jpg')
    assert aosp_default == img['glowy_hex']
    repl = {}
    for i, n in enumerate(PICKER, 1):
        repl[f'{GOOGLE}wallpaper_0{i}_1920x1280.jpg'] = img[n]
        repl[f'{GOOGLE}wallpaper_0{i}_1920x1280_small.jpg'] = small[n]
    patch_apk(l2, repl)
    patch_apk(os.path.join(S, 'framework/framework-res.apk'), {
        'res/drawable-xlarge-nodpi/default_wallpaper.jpg': aosp_default,
        'res/drawable-xlarge-mdpi/defaultlockscreenwallpaper.jpg': aosp_default,
    })
    # Settings' media-volume preview: Samsung's "Over the horizon (Preview)" -> AOSP "Media Volume"
    with zipfile.ZipFile(os.path.join(X86, 'app/Settings.apk')) as z:
        mv = z.read('res/raw/media_volume.ogg')
    patch_apk(os.path.join(S, 'app/Settings.apk'), {'res/raw/media_volume.ogg': mv})
    # SystemUI: hide Samsung's additions to the tablet system bar / notification panel by giving
    # the views 0 size (their visibility is set at runtime by Samsung's code, so "gone" in XML
    # would not stick; the views still exist, so findViewById users keep working).
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from axmlpatch import set_dim0
    sui = os.path.join(S, 'app/SystemUI.apk')
    with zipfile.ZipFile(sui) as z:
        bar = z.read('res/layout-xlarge/status_bar.xml')
        qs = z.read('res/layout-xlarge/quick_settings.xml')
    bar = set_dim0(bar, 0x7f0b0024, ['layout_width', 'layout_height'])   # id/screen_capture
    bar = set_dim0(bar, 0x7f0b002e, ['layout_width', 'layout_height'])   # id/traybar_handler (mini-apps tray)
    qs = set_dim0(qs, 0x7f0b000a, ['layout_height'])                     # id/quicksetting_container
    patch_apk(sui, {'res/layout-xlarge/status_bar.xml': bar, 'res/layout-xlarge/quick_settings.xml': qs})
    print('aospified: %d sounds replaced, %d deleted, wallpapers patched' % (len(SOUND_MAP), len(SOUND_DELETE)))


main()
