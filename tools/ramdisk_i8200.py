#!/usr/bin/env python3
"""boot.img for the GT-I8200 (S3 Mini VE, goldenve3g): I8200 stock kernel + the T110 Honeycomb
ramdisk, re-based on the I8200's own device files.

  - files identical between T110 and I8200 stock: the HC port's (edited) version
  - init.rc / init.pxa988.rc: the HC port's edits (T110 stock -> port) applied as a patch to
    the I8200 stock file (no fuzz, no rejects allowed)
  - files the port did not edit but that differ on the I8200 (charger, usb/ueventd rc): I8200 stock
  - lib/modules: I8200 stock (must match the I8200 kernel)
  - then the same edits ramdisk.py makes for the T110, plus I8200 ones (no bt532 hc_tsp.ko,
    no FM radio server)

usage: ramdisk_i8200.py <port_boot.img> <t110_stock_boot.img> <i8200_stock_boot.img> <out_boot.img>
"""
import difflib, gzip, os, shutil, subprocess, sys, tempfile, importlib.util

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('ramdisk', os.path.join(here, 'ramdisk.py'))
rd = importlib.util.module_from_spec(spec); spec.loader.exec_module(rd)
bootimg = rd.bootimg


def entries(img, tmp):
    bootimg.unpack(img, tmp)
    return rd.cpio_read(gzip.decompress(open(os.path.join(tmp, 'ramdisk'), 'rb').read()))


def apply_port_edits(t110_stock, port, i8200_stock, name):
    nl = lambda x: x if x.endswith('\n') else x + '\n'      # difflib has no "\ No newline" marker
    t110_stock, port, i8200_stock = nl(t110_stock), nl(port), nl(i8200_stock)
    diff = ''.join(difflib.unified_diff(t110_stock.splitlines(True), port.splitlines(True), 'a/' + name, 'b/' + name))
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, name), 'w').write(i8200_stock)
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '--no-backup-if-mismatch', '-d', d],
                           input=diff, capture_output=True, text=True)
        text = open(os.path.join(d, name)).read()
        rej = os.path.join(d, name + '.rej')
        if r.returncode != 0 and os.path.exists(rej):
            # a rejected hunk is acceptable only if all it does is comment lines out ("#HC# x" for
            # each removed "x"): then comment the same services out by name where the I8200 has them
            for hunk in open(rej).read().split('\n@@')[1:]:
                rm = [l[1:] for l in hunk.split('\n') if l.startswith('-') and not l.startswith('---')]
                add = [l[1:] for l in hunk.split('\n') if l.startswith('+') and not l.startswith('+++')]
                if [a for a in add if not a.startswith('#HC#')] or len(add) < len(rm):
                    sys.exit(f'{name}: rejected hunk is not a pure comment-out:\n@@{hunk}')
                for h in [l for l in rm if l.startswith('service ')]:
                    if h in text.split('\n'):
                        text = rd.comment_block(text, h)
                        print(f'{name}: commented out (rejected hunk): {h}')
                    else:
                        print(f'{name}: not on the I8200, nothing to do: {h}')
        elif r.returncode != 0:
            sys.exit(f'{name}: port edits do not apply to the I8200 file:\n{r.stdout}{r.stderr}')
        return text, r.stdout.strip()


def main(port_img, t110_img, i8200_img, out):
    tmp = out + '.d'
    shutil.rmtree(tmp, ignore_errors=True)
    pe = entries(port_img, tmp + '/port')
    te = {e['name']: e for e in entries(t110_img, tmp + '/t110')}
    ie_list = entries(i8200_img, tmp + '/i8200')
    ie = {e['name']: e for e in ie_list}

    res, names = [], set()
    for e in pe:
        n = e['name']
        if n.startswith('lib/modules/') and n != 'lib/modules':
            continue                                          # T110 (custom-kernel) modules
        if n in ('init.rc', 'init.pxa988.rc'):
            i8 = ie[n]['body'].decode()
            fm = ('\n# init.rc does not yet support applying capabilities, so run as root and\n'
                  '# let FMRadioServer drop uid to system with the right linux capabilities\n'
                  'service FMRadiod /system/bin/FMRadioServer\n    class main\n')
            tail = ''
            if n == 'init.pxa988.rc':
                # the I8200 file = T110 tail + an FM radio service appended; the port commented
                # that whole tail out (#HC#), so set the FM block aside and comment it the same way
                assert i8.rstrip('\n').endswith(fm.rstrip('\n')), 'unexpected I8200 init.pxa988.rc tail'
                i8 = i8.rstrip('\n')[:-len(fm.rstrip('\n'))]
                tail = ''.join('#HC# ' + l + '\n' for l in fm.strip('\n').split('\n'))
            body, log = apply_port_edits(te[n]['body'].decode(), e['body'].decode(), i8, n)
            print(log)
            e = dict(e, body=(body.rstrip('\n') + '\n' + tail).encode())
        elif n in te and n in ie and te[n]['body'] != ie[n]['body']:
            if e['body'] != te[n]['body']:
                sys.exit(f'{n}: edited by the port AND different on the I8200 - no merge rule')
            e = dict(e, body=ie[n]['body'])                  # not touched by the port: I8200 stock
            print('I8200 stock:', n)
        res.append(e); names.add(e['name'])
    for e in ie_list:                                         # I8200 modules (+ anything new)
        if e['name'] not in names:
            res.append(e); names.add(e['name'])
            print('from I8200:', e['name'])

    for e in res:
        n = e['name']
        if n in ('init.rc', 'init.pxa988.rc', 'init.honeycomb.rc', 'init.honeycomb.phase2.rc', 'default.prop'):
            t = rd.edit(n, e['body'].decode())
            if n == 'init.honeycomb.rc':
                t = t.replace('Experience userspace) on SM-T110', 'Experience userspace) on GT-I8200')
                old = ('    # /proc/hc_tsp: hcpowerd suspends the touch controller before powering the\n'
                       '    # panel down and resumes it before powering it up (see hc_tsp.c, hcpowerd.c)\n'
                       '    insmod /system/lib/modules/hc_tsp.ko\n')
                assert old in t
                t = t.replace(old, '    # (T110 only: hc_tsp.ko suspends the Zinitix bt532 touch IC. The I8200 has an\n'
                                   '    # Atmel mXT224, whose driver suspends itself.)\n')
            if n == 'default.prop':
                t = t.replace('on SM-T110 -- release build', 'on GT-I8200 -- release build')
            e['body'] = t.encode()

    k = os.path.join(tmp, 'i8200')       # I8200 kernel + header values
    open(os.path.join(k, 'ramdisk'), 'wb').write(gzip.compress(rd.cpio_write(res), 9, mtime=0))
    bootimg.repack(k, out)
    print('entries', len(res))


if __name__ == '__main__':
    main(*sys.argv[1:5])
