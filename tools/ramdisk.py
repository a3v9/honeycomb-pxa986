#!/usr/bin/env python3
"""Stage 3: boot.img = the P6200 port's T110 kernel + its (4.2-init) Honeycomb ramdisk,
with the ramdisk adjusted for the P7510 3.1 userspace. Edits are done on the cpio
entries themselves, so modes/owners of everything else stay byte-identical.

usage: ramdisk.py <port_boot.img> <out_boot.img>
"""
import gzip, io, os, re, sys, importlib.util

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('bootimg', os.path.join(here, 'bootimg.py'))
bootimg = importlib.util.module_from_spec(spec); spec.loader.exec_module(bootimg)


def cpio_read(data):
    ents, off = [], 0
    while True:
        h = data[off:off + 110]
        assert h[:6] in (b'070701', b'070702'), h[:6]
        f = [int(h[6 + 8 * i:14 + 8 * i], 16) for i in range(13)]
        ino, mode, uid, gid, nlink, mtime, fsz, dmaj, dmin, rmaj, rmin, nsz, chk = f
        name = data[off + 110:off + 110 + nsz - 1].decode()
        off = (off + 110 + nsz + 3) & ~3
        body = data[off:off + fsz]
        off = (off + fsz + 3) & ~3
        if name == 'TRAILER!!!':
            return ents
        ents.append(dict(name=name, mode=mode, uid=uid, gid=gid, mtime=mtime, body=body,
                         dmaj=dmaj, dmin=dmin, rmaj=rmaj, rmin=rmin))


def cpio_write(ents):
    out = io.BytesIO()
    def put(e, ino):
        n = e['name'].encode() + b'\0'
        h = '070701' + ''.join('%08X' % v for v in (
            ino, e['mode'], e['uid'], e['gid'], 1, e['mtime'], len(e['body']),
            e['dmaj'], e['dmin'], e['rmaj'], e['rmin'], len(n), 0))
        out.write(h.encode() + n); out.write(b'\0' * ((-out.tell()) % 4))
        out.write(e['body']); out.write(b'\0' * ((-out.tell()) % 4))
    for i, e in enumerate(ents):
        put(e, 300000 + i)
    put(dict(name='TRAILER!!!', mode=0, uid=0, gid=0, mtime=0, body=b'', dmaj=0, dmin=0, rmaj=0, rmin=0), 0)
    out.write(b'\0' * ((-out.tell()) % 512))
    return out.getvalue()


def comment_block(text, header):
    """Prefix '#AOSP31# ' to an init.rc section starting with the exact line `header`."""
    lines, out, inside = text.split('\n'), [], False
    for l in lines:
        if l == header:
            inside = True
        elif inside and not l.strip():       # these blocks have no inner blank lines
            inside = False
        out.append('#AOSP31# ' + l if inside and l.strip() else l)
    assert any(l == header for l in lines), header
    return '\n'.join(out)


def edit(name, t):
    if name == 'init.rc':
        t = comment_block(t, 'service mobex-daemon /system/bin/npsmobex')   # Kies, not in P7510 build
    elif name == 'init.pxa988.rc':
        t = comment_block(t, 'service mfgloader /system/bin/mfgloader')     # factory Wi-Fi test mode
        t = comment_block(t, 'service wlandutservice /system/bin/wlandutservice')
    elif name == 'init.honeycomb.phase2.rc':
        # The P7510 (3.1) libnetutils starts DHCP Gingerbread-style: ctl.start "dhcpcd:wlan0"
        # and waits for init.svc.dhcpcd (the P6200 3.2 one used dhcpcd_wlan0). Without this
        # service Wi-Fi associates, then times out "waiting for dhcpcd to start".
        old_svc = 'service iprenew_wlan0 /system/bin/dhcpcd -n\n    class main\n    disabled\n    oneshot\n'
        assert old_svc in t
        t = t.replace(old_svc, old_svc + '''
# Honeycomb 3.1 (P7510) libnetutils: ctl.start dhcpcd:<iface>, waits for init.svc.dhcpcd
# (dynamic argument = interface; same definition as the P7510's init.p3.rc)
service dhcpcd /system/bin/dhcpcd -ABKL
    class main
    disabled
    oneshot
''')
    elif name == 'init.honeycomb.rc':
        t = t.replace('# Honeycomb 3.2 (GT-P6200 userspace) on SM-T110 (PXA986, kernel 3.4) -- glue',
                      '# AOSP Honeycomb 3.1 (GT-P7510 Google Experience userspace) on SM-T110\n'
                      '# (PXA986, kernel 3.4) -- glue; T110 hardware layer from the P6200-to-T110 port')
        # P7510 SurfaceFlinger starts "bootanim" (= AOSP /system/bin/bootanimation, init.rc);
        # Samsung's qmg player of the P6200 build is gone.
        t = comment_block(t, 'service samsungani /system/bin/samsungani')
        # Samsung SurfaceFlinger::bootFinished() (P6200 and P7510 alike) only sets
        # dev.sfbootcomplete=1 and stops "playsound"; it never stops "bootanim", because
        # Samsung's own player quits by itself. AOSP bootanimation does not, so without
        # this it loops on top of the UI forever. boot_completed is a second trigger.
        old_stop = ('on property:dev.sfbootcomplete=1\n    stop samsungani\n')
        assert old_stop in t
        t = t.replace(old_stop, 'on property:dev.sfbootcomplete=1\n    stop bootanim\n\n'
                                'on property:sys.boot_completed=1\n    stop bootanim\n')
        t = t.replace('# stops "playsound"; samsungani exits by itself on that property. Stop it\n'
                      '# here as well so an animation can never stay on top of the UI.',
                      '# stops "playsound"; Samsung\'s player exited by itself on that property, AOSP\n'
                      '# bootanimation does not: stop it here so it can never stay on top of the UI.')
        t = t.replace("# Samsung's SurfaceFlinger starts the boot animation as service \"samsungani\":",
                      '# (P6200 build only) Samsung\'s SurfaceFlinger started the boot animation as "samsungani":')
    elif name == 'default.prop':
        t = t.replace('# P6200 to T110 (Honeycomb 3.2 on SM-T110) -- release build',
                      '# AOSP Honeycomb 3.1 on SM-T110 -- release build')
        # adb ON by default (still switchable in Settings > Applications > Development):
        # system_server copies persist.service.adb.enable into the USB debugging setting
        # at boot, hcadbd follows that setting.
        t = t.replace('# adb is off until Settings > Applications > Development > USB debugging is\n'
                      '# switched on (hcadbd maps it onto persist.sys.usb.config).',
                      '# adb is ON after a fresh install; Settings > Applications > Development >\n'
                      '# USB debugging switches it off/on (hcadbd maps it onto persist.sys.usb.config).')
        for a, b in (('persist.sys.usb.config=mtp\n', 'persist.sys.usb.config=mtp,adb\n'),
                     ('persist.service.adb.enable=0\n', 'persist.service.adb.enable=1\n')):
            assert a in t, a
            t = t.replace(a, b)
    return t


def main(src, dst):
    d = open(src, 'rb').read()
    tmp = dst + '.d'
    bootimg.unpack(src, tmp)
    raw = gzip.decompress(open(os.path.join(tmp, 'ramdisk'), 'rb').read())
    ents = cpio_read(raw)
    changed = []
    for e in ents:
        if e['name'] in ('init.rc', 'init.pxa988.rc', 'init.honeycomb.rc', 'init.honeycomb.phase2.rc', 'default.prop'):
            old = e['body'].decode()
            new = edit(e['name'], old)
            if new != old:
                e['body'] = new.encode(); changed.append(e['name'])
    assert len(changed) == 5, changed
    open(os.path.join(tmp, 'ramdisk'), 'wb').write(gzip.compress(cpio_write(ents), 9, mtime=0))
    bootimg.repack(tmp, dst)
    # round-trip check: every untouched entry identical
    chk = cpio_read(gzip.decompress(open(os.path.join(tmp, 'ramdisk'), 'rb').read()))
    orig = {e['name']: e for e in cpio_read(raw)}
    for e in chk:
        o = orig[e['name']]
        for k in ('mode', 'uid', 'gid', 'rmaj', 'rmin'):
            assert e[k] == o[k], (e['name'], k)
        if e['name'] not in changed:
            assert e['body'] == o['body'], e['name']
    print('ramdisk entries:', len(chk), 'edited:', changed)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
